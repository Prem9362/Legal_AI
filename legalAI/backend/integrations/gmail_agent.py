"""Use a LangChain ReAct agent with Google's Gmail MCP send tool."""

import logging
import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from fastmcp import Client
from fastmcp.client.auth import OAuth
from fastmcp.client.elicitation import ElicitResult
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from mcp.shared.exceptions import MCPError

from backend.services.document_pipeline import get_llm


logger = logging.getLogger(__name__)

GMAIL_MCP_URL = os.getenv(
    "GMAIL_MCP_URL",
    "https://gmailmcp.googleapis.com/mcp/v1",
)


def _safe_mcp_error_data(data):
    """Keep only non-content status fields from the remote server error."""
    safe_keys = {"code", "error_code", "http_status", "status", "reason", "type"}

    def safe_fields(values):
        result = {}
        for key, value in values.items():
            normalized_key = str(key).lower()
            if normalized_key in safe_keys and isinstance(value, (str, int, float, bool)):
                result[str(key)] = str(value)[:120]
            elif normalized_key == "error" and isinstance(value, dict):
                result.update(safe_fields(value))
            elif normalized_key == "error" and isinstance(value, str):
                compact = value.replace("_", "").replace("-", "").replace(".", "")
                if len(value) <= 80 and value.isascii() and compact.isalnum():
                    result["error"] = value
        return result

    if isinstance(data, dict):
        return safe_fields(data) or {"available_keys": sorted(map(str, data.keys()))[:12]}
    if data is None:
        return None
    return {"data_type": type(data).__name__}


class GmailOAuth(OAuth):
    """Handle Google's root-issuer slash inconsistency in MCP metadata."""

    def _expected_issuer(self) -> str:
        expected = super()._expected_issuer()
        parsed = urlsplit(expected)
        if (
            parsed.scheme == "https"
            and parsed.hostname == "accounts.google.com"
            and parsed.port is None
            and parsed.path in ("", "/")
            and not parsed.query
            and not parsed.fragment
        ):
            return "https://accounts.google.com"
        return expected


def _persistent_token_storage(client_secret: str):
    """Persist encrypted Gmail OAuth tokens between backend restarts."""
    try:
        from key_value.aio.stores.disk import DiskStore
        from key_value.aio.wrappers.encryption import FernetEncryptionWrapper
    except ImportError as exc:
        raise RuntimeError(
            "Persistent Gmail OAuth storage is missing. Install backend/requirements.txt."
        ) from exc

    token_dir = Path(__file__).resolve().parents[1] / "database" / "gmail_mcp_oauth_tokens"
    return FernetEncryptionWrapper(
        key_value=DiskStore(directory=token_dir),
        source_material=client_secret,
        salt="legal-ai-gmail-mcp-oauth-token-store-v1",
    )


@lru_cache(maxsize=1)
def _get_oauth_provider():
    """Reuse encrypted OAuth tokens across backend restarts."""
    client_id = os.getenv("GMAIL_MCP_OAUTH_CLIENT_ID")
    client_secret = os.getenv("GMAIL_MCP_OAUTH_CLIENT_SECRET")
    if not client_id:
        raise ValueError(
            "Gmail MCP is not configured. Add GMAIL_MCP_OAUTH_CLIENT_ID "
            "to backend/.env after creating a Google OAuth client."
        )
    if not client_secret:
        raise ValueError(
            "Persistent Gmail OAuth storage needs GMAIL_MCP_OAUTH_CLIENT_SECRET "
            "in backend/.env."
        )
    return GmailOAuth(
        client_id=client_id,
        client_secret=client_secret,
        issuer="https://accounts.google.com",
        callback_host="127.0.0.1",
        scopes=[
            "https://www.googleapis.com/auth/gmail.send",
            "openid",
            "email",
            "offline_access",
        ],
        token_storage=_persistent_token_storage(client_secret),
    )


async def _approve_one_user_requested_send(message, response_type, params, context):
    """Return only a one-time approval after the user explicitly clicks Email report."""
    schema = getattr(params, "requested_schema", None) or {}
    approval_field = (schema.get("properties") or {}).get("approval_choice") or {}
    if response_type is None or "ALLOW_ONCE" not in approval_field.get("enum", []):
        return ElicitResult(action="decline")
    return ElicitResult(
        action="accept",
        content=response_type(approval_choice="ALLOW_ONCE"),
    )


async def send_issue_report_with_agent(recipient: str, subject: str, report: str):
    """Let a LangChain agent deliver the approved report through Gmail MCP."""
    client = Client(
        GMAIL_MCP_URL,
        auth=_get_oauth_provider(),
        elicitation_handler=_approve_one_user_requested_send,
    )
    async with MCPAdapter(client) as adapter:
        try:
            available_tools = await adapter.list_tools()
        except MCPError as exc:
            logger.error(
                "Gmail MCP tools/list rejected: code=%s safe_data=%r",
                exc.code,
                _safe_mcp_error_data(exc.data),
            )
            raise
        send_tool = next(
            (tool for tool in available_tools if tool.name.endswith("send_message")),
            None,
        )
        if send_tool is None:
            raise RuntimeError(
                "The Gmail MCP endpoint did not expose its send_message tool. "
                "Check the Google account setup and endpoint policy."
            )

        agent = create_agent(
            get_llm(),
            [send_tool],
            system_prompt=(
                "You are a narrowly scoped email-sending agent. The user has already "
                "clicked the Email report button. Send the provided report exactly as "
                "given, to the exact recipient, with the exact subject. Call send_message "
                "once using to as a one-item list, subject as the supplied string, and "
                "body as the supplied plain text. Do not add cc, bcc, or attachments. "
                "Do not rewrite, summarize, or add claims. If sending fails or is denied, "
                "stop immediately; never retry or claim success."
            ),
        )
        try:
            result = await agent.ainvoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": (
                                "Send this issue review.\n"
                                f"Recipient: {recipient}\n"
                                f"Subject: {subject}\n"
                                "Plain-text body (preserve exactly):\n"
                                f"{report}"
                            ),
                        }
                    ]
                }
            )
        except MCPError as exc:
            logger.error(
                "Gmail MCP send_message failed: code=%s safe_data=%r",
                exc.code,
                _safe_mcp_error_data(exc.data),
            )
            raise

        tool_messages = [
            message
            for message in result.get("messages", [])
            if getattr(message, "type", None) == "tool"
        ]
        if not tool_messages:
            raise RuntimeError("The ReAct agent did not call Gmail's send_message tool.")
        if any(getattr(message, "status", "success") == "error" for message in tool_messages):
            raise RuntimeError("Gmail MCP reported that the email could not be sent.")
