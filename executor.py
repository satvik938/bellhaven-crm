import json

from crm_client import CRMClient
from database import get_proposal, save_execution

def execute_proposal(proposal_id: int) -> dict:
    proposal = get_proposal(proposal_id)
    if not proposal:
        raise RuntimeError("Proposal not found")
    if proposal["status"] != "pending":
        raise RuntimeError(f"Proposal already decided: {proposal['status']}")

    payload = json.loads(proposal["payload_json"])
    execution = (
        json.loads(proposal["execution_json"])
        if proposal.get("execution_json")
        else {}
    )
    client = CRMClient()
    action = proposal["action"]

    if action in {"UPDATE_ACCOUNT", "MARK_DUPLICATE", "FLAG_STALE"}:
        result = client.update_account(payload["account_id"], payload["update"])
        return {"updated_account": result}

    if action == "CREATE_ACCOUNT":
        # Retry-safe within the review DB: reuse the created id if it was already stored.
        if execution.get("new_account_id"):
            return execution
        created = client.create_account(payload["create"])
        execution = {
           "new_account_id": created.get("account_id") or created.get("id"),
            "created_account": created,
        }
        save_execution(proposal_id, execution)
        return execution

    if action == "CHOW_CREATE":
        old_account_id = payload["old_account_id"]

    # If the new account was already created during a previous partial run,
    # reuse it instead of creating another duplicate.
    if execution.get("new_account_id"):
        new_id = execution["new_account_id"]
        created = execution.get("created_account", {})

    else:
        created = client.create_account(payload["new_account"])

        new_id = created.get("account_id") or created.get("id")

        if not new_id:
            raise RuntimeError(
                f"CRM create response did not contain an account id: {created}"
            )

        execution = {
            "new_account_id": new_id,
            "created_account": created,
        }

        # Save immediately in case linking the old account fails later.
        save_execution(proposal_id, execution)

    linked_old = client.update_account(
        old_account_id,
        {
            "chow_current_account": new_id
        },
    )

    execution["linked_old_account"] = linked_old

    save_execution(proposal_id, execution)

    return execution

    raise RuntimeError(f"Unsupported proposal action: {action}")
