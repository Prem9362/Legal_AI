import logging
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.api.dependencies import get_active_document_id, get_user_id
from backend.integrations.gmail_agent import send_issue_report_with_agent
from backend.services import document_pipeline as pipeline
from backend.storage.postgres import save_contract_flags

logger = logging.getLogger(__name__)
router = APIRouter()


class FlagRequest(BaseModel):
    perspective: str


class FindingForEmail(BaseModel):
    title: str
    severity: str
    reason: str
    evidence: str
    category: str | None = None
    page: int | None = None


class EmailReportRequest(BaseModel):
    recipient: str
    perspective: str
    flags: list[FindingForEmail]


@router.post("/api/flags")
def flag_contract(
    body: FlagRequest,
    user_id: str = Depends(get_user_id),
    document_id: str = Depends(get_active_document_id),
):
    if body.perspective.lower() not in ("client", "vendor"):
        raise HTTPException(status_code=400, detail="Choose Client or Vendor.")

    document = pipeline.get_indexed_document_info(user_id, document_id)
    if not document:
        raise HTTPException(status_code=400, detail="Please upload or select an indexed PDF first.")
    filename = document["filename"]

    try:
        results = pipeline.analyze_issues(
            body.perspective,
            user_id=user_id,
            document_id=document_id,
        )
        saved = save_contract_flags(filename, body.perspective, results, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Issue review failed: {exc}")
    return {
        **results,
        "filename": filename,
        "pdf_saved": document["pdf_saved"],
        "saved": saved,
    }


@router.post("/api/flags/email-report")
async def email_issue_report(
    body: EmailReportRequest,
    user_id: str = Depends(get_user_id),
    document_id: str = Depends(get_active_document_id),
):
    if body.perspective.lower() not in ("client", "vendor"):
        raise HTTPException(status_code=400, detail="Choose Client or Vendor.")
    if (
        len(body.recipient) > 254
        or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", body.recipient.strip())
    ):
        raise HTTPException(status_code=400, detail="Enter a valid recipient email address.")
    if len(body.flags) > 100:
        raise HTTPException(status_code=400, detail="This report contains too many findings.")

    document = pipeline.get_indexed_document_info(user_id, document_id)
    if not document:
        raise HTTPException(status_code=400, detail="The selected document is no longer available.")

    lines = [
        "Legal AI Assistant - Contract issue review",
        f"Document: {document['filename']}",
        f"Reviewed as: {body.perspective.title()}",
        "",
        "Findings:",
    ]
    if not body.flags:
        lines.append("No potential issues were identified in the reviewed text.")
    for index, flag in enumerate(body.flags, start=1):
        lines.extend([
            "",
            f"{index}. {flag.title} ({flag.severity} priority)",
            f"Why it matters: {flag.reason}",
            f"Evidence: {flag.evidence}",
            f"Category: {flag.category or 'Contract finding'}",
            f"Page: {flag.page if flag.page is not None else 'Not available'}",
        ])
    lines.extend(["", "AI-assisted review for consideration, not legal advice."])
    report = "\n".join(lines)
    try:
        await send_issue_report_with_agent(
            recipient=body.recipient.strip(),
            subject=f"[Legal AI] Issue review: {document['filename']}",
            report=report,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Gmail MCP issue-report send failed")
        raise HTTPException(
            status_code=502,
            detail=(
                "Email could not be sent. Check the backend console for the "
                "Gmail MCP error details."
            ),
        ) from exc

    return {"message": "Issue review email sent successfully."}
