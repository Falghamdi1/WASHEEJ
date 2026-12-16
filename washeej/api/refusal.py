"""Stage 5 slice a: every refusal the API gives has a stable code (docs/program/19_Stage5_Plan.md).

The answer is {"detail": <English text, as before>, "code": <code>}. The web shows the code's text in the user's
language (web/src/refusals.ts, which must list exactly these codes: tests/test_s5_refusals.py). The English detail is what
the audit log keeps. Nothing is translated by matching message text.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

# code -> English text (the default detail)
CODES: dict[str, str] = {
    # access and sign-in
    "sign_in": "sign in",
    "role_not_allowed": "your role may not do this",
    "platform_off": "platform mode is off",
    "contacts_not_allowed": "your role may not see contacts",
    # not found
    "case_not_found": "case not found",
    "case_not_processed": "case not processed yet",
    "customer_not_delivered": "customer not delivered yet",
    "unknown_step": "unknown step",
    "no_such_action": "no such action",
    "no_such_notification": "no such notification",
    "no_such_user": "no such user",
    "no_such_grant": "no such grant",
    "dataset_not_loaded": "dataset not loaded",
    "unknown_dataset": "unknown dataset",
    "customer_not_in_dataset": "customer not in this dataset",
    # case workflow (washeej/ops/service.py)
    "step_not_allowed_in_status": "this step cannot be taken on a case in its current status",
    "escalation_needs_reason": "an escalation needs a reason",
    "no_rm_covers_customer": "no relationship manager covers this customer",
    "rm_cannot_escalate_own": "you are this case's relationship manager: review it, or escalate to a supervisor",
    "close_needs_explanation": "closing a case needs an explanation",
    "open_actions_first": "finish or cancel the open actions first",
    "supervisor_only_return": "only a supervisor returns an escalation",
    # supervisor approval (Stage 5 slice c)
    "awaiting_approval": "this case is waiting for a supervisor's approval",
    "no_supervisor_to_approve": "no other supervisor of this team can approve this step",
    "no_pending_approval": "this case is not waiting for an approval",
    "approval_needs_team_supervisor": "only a supervisor of the relationship manager's team can decide this",
    "cannot_approve_own_request": "you asked for this step: another supervisor must decide it",
    "refusal_needs_note": "a refusal needs a note",
    # resolution outcomes (Stage 5 slice d)
    "close_needs_outcome": "closing a case needs an outcome from the list",
    "unknown_outcome": "unknown outcome",
    "unknown_action_type": "unknown action type",
    "action_not_allowed_in_status": "an action cannot be added to a case in its current status",
    "owner_not_eligible": "the owner must be a manager or supervisor who can see this case",
    "action_step_not_allowed": "the action cannot move to that status",
    "supervisor_escalation_returned_by_supervisor": "a supervisor escalation is finished by the supervisor returning it",
    "action_done_needs_outcome": "a finished action needs an outcome",
    "action_cancel_needs_reason": "a cancelled action needs a reason",
    "decision_invalid": "the decision is not valid",
    # administration
    "account_fields_needed": "an email, a known role and a password of at least 10 characters are needed",
    "email_taken": "that email already has an account",
    "unknown_role": "unknown role",
    "admin_own_account": "an administrator does not change their own account here",
    "grant_fields_needed": "a grant needs a known kind and a value",
    # live lab and system
    "choose_dataset_first": "choose a dataset first",
    "unknown_action": "unknown action",
    "lab_request_invalid": "the live lab could not do that",
    "finish_replay_first": "finish the replay first: evaluation is only done after processing",
    "import_too_large": "import larger than 25 MB",
    "import_bad_json": "expected JSON with name and files",
    "import_bad_name": "name: 1-40 lower-case letters, digits or _",
    "import_missing_files": "files: customers and monthly are required",
    "import_bad_csv": "a file is not a readable CSV",
    "dataset_exists": "a dataset with this name already exists",
    "unknown_filter_value": "unknown filter value",
    "pdf_unavailable": "PDF engine unavailable; use the page's Print / Save as PDF instead",
    "pdf_timeout": "PDF engine timed out; use the page's Print / Save as PDF instead",
}


class Refused(HTTPException):
    def __init__(self, status: int, code: str, detail: str | None = None):
        if code not in CODES:
            raise ValueError(f"unknown refusal code {code!r}")
        super().__init__(status, detail if detail is not None else CODES[code])
        self.code = code


def refuse(status: int, code: str, detail: str | None = None) -> Refused:
    """raise refuse(409, "open_actions_first"); detail defaults to the code's English text."""
    return Refused(status, code, detail)


async def _answer(request: Request, exc: Refused) -> JSONResponse:
    return JSONResponse({"detail": exc.detail, "code": exc.code}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


def install(app: FastAPI) -> None:
    app.add_exception_handler(Refused, _answer)
