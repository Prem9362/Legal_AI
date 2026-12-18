"""Use a LangChain ReAct agent with Google's Gmail MCP send tool."""

import os
from functools import lru_cache

from fastmcp import Client
from fastmcp.client.auth import OAuth
from fastmcp.client.elicitation import ElicitResult
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

from backend.services.document_pipeline import get_llm


GMAIL_MCP_URL = os.getenv(
    "GMAIL_MCP_URL",
    "https://gmailmcp.googleapis.com/mcp/v1",
)


@lru_cache(maxsize=1)
def _get_oauth_provider():
    """Reuse OAuth token state while this FastAPI process remains running."""
    client_id = os.getenv("GMAIL_MCP_OAUTH_CLIENT_ID")
    if not client_id:
        raise ValueError(
            "Gmail MCP is not configured. Add GMAIL_MCP_OAUTH_CLIENT_ID "
            "to backend/.env after creating a Google OAuth client."
        )
    return OAuth(
        client_id=client_id,
        client_secret=os.getenv("GMAIL_MCP_OAUTH_CLIENT_SECRET") or None,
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
        available_tools = await adapter.list_tools()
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
                "given, to the exact recipient, with the exact subject. Do not rewrite, "
                "summarize, or add claims. Call the send_message tool exactly once. "
                "If the tool fails, report failure; never claim an email was sent unless "
                "the tool call succeeded."
            ),
        )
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

        tool_messages = [
            message
            for message in result.get("messages", [])
            if getattr(message, "type", None) == "tool"
        ]
        if not tool_messages:
            raise RuntimeError("The ReAct agent did not call Gmail's send_message tool.")
        if any(getattr(message, "status", "success") == "error" for message in tool_messages):
            raise RuntimeError("Gmail MCP reported that the email could not be sent.")
