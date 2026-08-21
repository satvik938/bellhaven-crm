import json
from collections import defaultdict

from config import (
    CONFIDENT_MATCH_THRESHOLD,
    DUPLICATE_MATCH_THRESHOLD,
    POSSIBLE_MATCH_THRESHOLD,
)
from crm_client import CRMClient
from database import add_proposal, init_db
from matcher import actual_key, rank_matches, value
from scraper import scrape_all_communities
from utils import normalize_text, stable_hash

def account_id(account: dict):
    return account.get("account_id")

def numeric(value_):
    try:
        return float(value_ or 0)
    except (TypeError, ValueError):
        return 0.0

def find_bellhaven_parent(accounts: list[dict]) -> dict:
    """
    Prefer exact Bellhaven Senior Living with no parent.
    Fail loudly if we cannot identify it safely.
    """
    candidates = []
    for a in accounts:
        name = normalize_text(value(a, "name"))
        if "bellhaven" in name:
            candidates.append(a)

    exact = [
        a for a in candidates
        if normalize_text(value(a, "name")) in {
            "bellhaven senior living",
            "bellhaven senior living parent account"
        }
    ]
    exact_parentless = [a for a in exact if not value(a, "parent_id")]

    if len(exact_parentless) == 1:
        return exact_parentless[0]
    if len(exact) == 1:
        return exact[0]

    print("Could not safely identify one Bellhaven parent account.")
    print("Candidates:")
    for c in candidates:
        print({
            "id": account_id(c),
            "name": value(c, "name"),
            "parent_id": value(c, "parent_id"),
            "status": value(c, "status"),
        })
    raise RuntimeError(
        "Identify the Bellhaven parent in the CRM and tighten find_bellhaven_parent()."
    )

def supported_update_fields(account: dict, web: dict) -> dict:
    """
    Only proposes fields that already exist on this account.
    This protects us from guessing the sandbox schema.
    """
    proposed = {}
    for logical in ("name", "address", "city", "state", "zip"):
        key = actual_key(account, logical)
        if not key:
            continue
        web_val = web.get(logical, "")
        crm_val = account.get(key, "")
        if web_val and normalize_text(web_val) != normalize_text(crm_val):
            proposed[key] = web_val
    return proposed

def create_payload(web: dict, parent_id) -> dict:
    return {
        "name": web["name"],
        "billing_street": web["address"],
        "billing_city": web["city"],
        "billing_state": web["state"],
        "billing_zip": web["zip"],
        "parent_id": parent_id,
        "status": "Active",
        "note": (
            "Created from Bellhaven website reconciliation. "
            f"Source: {web['website_url']}"
        ),
    }

def propose(action, target, facility_name, title, evidence, payload):
    key = stable_hash(
        action,
        None if target is None else str(target),
        facility_name,
        payload,
    )
    return add_proposal(
        proposal_key=key,
        action=action,
        target_account_id=target,
        facility_name=facility_name,
        title=title,
        evidence=evidence,
        payload=payload,
    )

def run_pipeline():
    init_db()
    client = CRMClient()

    print("1/4 Scraping Bellhaven website...")
    facilities = scrape_all_communities()
    print(f"   Scraped {len(facilities)} website facilities")

    print("2/4 Pulling CRM accounts...")
    accounts = client.list_accounts()
    print(f"   Pulled {len(accounts)} CRM accounts")

    parent = find_bellhaven_parent(accounts)
    parent_id = account_id(parent)
    print(f"   Bellhaven parent: {value(parent, 'name')} (id={parent_id})")

    print("3/4 Matching and creating review proposals...")
    matched_account_ids = set()
    facility_to_strong_matches = defaultdict(list)
    created = 0

    for web in facilities:
        ranked = rank_matches(web, accounts)
        best = ranked[0] if ranked else None

        if not best or best["score"] < POSSIBLE_MATCH_THRESHOLD:
            evidence = {
                "classification": "no_crm_match",
                "best_score": best["score"] if best else None,
                "website": web,
            }
            payload = {"create": create_payload(web, parent_id)}
            if propose(
                "CREATE_ACCOUNT",
                None,
                web["name"],
                "Website facility has no reliable CRM match",
                evidence,
                payload,
            ):
                created += 1
            continue

        account = best["account"]
        aid = account_id(account)
        score = best["score"]
        evidence = {
            "classification": (
                "confident_match" if score >= CONFIDENT_MATCH_THRESHOLD
                else "needs_review"
            ),
            "match_score": score,
            "match_evidence": best["evidence"],
            "website": web,
            "crm_account": account,
        }

        # Low-confidence candidate: do not mutate automatically; let reviewer see it.
        if score < CONFIDENT_MATCH_THRESHOLD:
            payload = {
                "account_id": aid,
                "update": {
                    "status": "Needs Review",
                    "note": (
                        f"Bellhaven reconciliation found a possible match "
                        f"(score={score}) for website facility {web['name']}. "
                        f"Source: {web['website_url']}"
                    ),
                },
            }
            if propose(
                "UPDATE_ACCOUNT",
                aid,
                web["name"],
                "Possible match requires human review",
                evidence,
                payload,
            ):
                created += 1
            continue

        matched_account_ids.add(str(aid))
        facility_to_strong_matches[web["website_url"]].append(best)

        updates = supported_update_fields(account, web)
        current_parent = value(account, "parent_id")

        parent_wrong = str(current_parent or "") != str(parent_id or "")
        if parent_wrong:
            lifetime_revenue = numeric(value(account, "lifetime_revenue"))
            outstanding_ar = numeric(value(account, "outstanding_ar"))

            if lifetime_revenue > 0 and outstanding_ar > 0:
                # SOP: old account is preserved; create a new current account and link old -> new.
                payload = {
                    "old_account_id": aid,
                    "new_account": create_payload(web, parent_id),
                }
                evidence["chow_rule"] = {
                    "lifetime_revenue": lifetime_revenue,
                    "outstanding_ar": outstanding_ar,
                    "decision": "create_new_and_link_old",
                }
                if propose(
                    "CHOW_CREATE",
                    aid,
                    web["name"],
                    "CHOW: preserve old billing account and create current Bellhaven account",
                    evidence,
                    payload,
                ):
                    created += 1
                # Do not separately propose field updates to the old account.
                continue
            else:
                parent_key = actual_key(account, "parent_id") or "parent_id"
                updates[parent_key] = parent_id
                evidence["chow_rule"] = {
                    "lifetime_revenue": lifetime_revenue,
                    "outstanding_ar": outstanding_ar,
                    "decision": "direct_reparent_allowed",
                }

        if updates:
            note_key = actual_key(account, "note")
            if note_key:
                updates[note_key] = (
                    f"Updated by Bellhaven website reconciliation. "
                    f"Source: {web['website_url']}"
                )
            payload = {"account_id": aid, "update": updates}
            if propose(
                "UPDATE_ACCOUNT",
                aid,
                web["name"],
                "CRM account differs from Bellhaven website",
                evidence,
                payload,
            ):
                created += 1

        # Detect a second extremely strong account for the same website facility.
        if len(ranked) > 1:
            second = ranked[1]
            if (
                second["score"] >= DUPLICATE_MATCH_THRESHOLD
                and second["evidence"].get("zip_exact")
                and second["evidence"].get("street_number_exact")
            ):
                a2 = second["account"]
                a2id = account_id(a2)

                # Pick survivor conservatively:
                # prefer higher revenue, then best score.
                first_value = (
                    numeric(value(account, "lifetime_revenue"))
                    + numeric(value(account, "outstanding_ar"))
                )
                second_value = (
                    numeric(value(a2, "lifetime_revenue"))
                    + numeric(value(a2, "outstanding_ar"))
                )

                survivor, loser = (account, a2)
                survivor_score, loser_score = (score, second["score"])
                if second_value > first_value:
                    survivor, loser = a2, account
                    survivor_score, loser_score = second["score"], score

                loser_id = account_id(loser)
                survivor_id = account_id(survivor)

                duplicate_update = {
                    "duplicate_of_account": survivor_id,
                    "status": "Inactive",
                    "note": (
                        f"Marked duplicate during Bellhaven reconciliation. "
                        f"Surviving account id={survivor_id}. "
                        f"Website source: {web['website_url']}"
                    ),
                }
                evidence_dup = {
                    "classification": "probable_duplicate",
                    "website": web,
                    "survivor": survivor,
                    "loser": loser,
                    "survivor_match_score": survivor_score,
                    "loser_match_score": loser_score,
                }
                payload = {
                    "account_id": loser_id,
                    "update": duplicate_update,
                }
                if propose(
                    "MARK_DUPLICATE",
                    loser_id,
                    web["name"],
                    "Probable duplicate CRM account",
                    evidence_dup,
                    payload,
                ):
                    created += 1

    # CRM accounts currently under Bellhaven but not matched to any website location.
    for account in accounts:
        aid = account_id(account)
        if str(value(account, "parent_id") or "") != str(parent_id):
            continue
        if str(aid) in matched_account_ids:
            continue
        if str(aid) == str(parent_id):
            continue

        evidence = {
            "classification": "crm_under_bellhaven_missing_from_website",
            "crm_account": account,
        }
        # Conservative: flag Needs Review rather than assert it is inactive.
        payload = {
            "account_id": aid,
            "update": {
                "status": "Needs Review",
                "note": (
                    "Account is currently under Bellhaven in CRM but no confident "
                    "current Bellhaven website location matched it. Verify whether "
                    "it was sold, closed, renamed, or duplicated before inactivating."
                ),
            },
        }
        if propose(
            "FLAG_STALE",
            aid,
            value(account, "name"),
            "Bellhaven CRM account not found on current website",
            evidence,
            payload,
        ):
            created += 1

    print(f"4/4 Done. Added {created} new proposal(s).")
    print("Run: uvicorn app:app --reload")
    print("Then open: http://127.0.0.1:8000")

if __name__ == "__main__":
    run_pipeline()
