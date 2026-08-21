from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from database import init_db, list_proposals, mark_decision
from executor import execute_proposal

app = FastAPI(title="Bellhaven CRM Review")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

@app.on_event("startup")
def startup():
    init_db()

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    pending = list_proposals("pending")
    decided = [p for p in list_proposals() if p["status"] != "pending"][:30]
    return templates.TemplateResponse(
        "review.html",
        {
            "request": request,
            "pending": pending,
            "decided": decided,
            "message": request.query_params.get("message", ""),
            "error": request.query_params.get("error", ""),
        },
    )

@app.post("/approve/{proposal_id}")
def approve(proposal_id: int):
    try:
        result = execute_proposal(proposal_id)
        mark_decision(proposal_id, "approved", result)
        return RedirectResponse(
            url=f"/?message=Approved+proposal+{proposal_id}",
            status_code=303,
        )
    except Exception as exc:
        return RedirectResponse(
            url=f"/?error=Approval+failed:+{str(exc)}",
            status_code=303,
        )

@app.post("/reject/{proposal_id}")
def reject(proposal_id: int):
    mark_decision(proposal_id, "rejected", {"reason": "Rejected by reviewer"})
    return RedirectResponse(
        url=f"/?message=Rejected+proposal+{proposal_id}",
        status_code=303,
    )

@app.get("/health")
def health():
    return {"ok": True}
