from rapidfuzz.fuzz import ratio

from utils import (
    normalize_name,
    normalize_text,
    normalize_zip,
    street_number,
)

FIELD_ALIASES = {
    "name": ["name"],
    "address": ["billing_street"],
    "city": ["billing_city"],
    "state": ["billing_state"],
    "zip": ["billing_zip"],
    "parent_id": ["parent_id"],
    "status": ["status"],
    "note": ["note"],
    "lifetime_revenue": ["lifetime_revenue"],
    "outstanding_ar": ["outstanding_ar"],
    "duplicate_of_account": ["duplicate_of_account"],
    "chow_current_account": ["chow_current_account"],
}
def actual_key(account: dict, logical_name: str) -> str | None:
    for key in FIELD_ALIASES[logical_name]:
        if key in account:
            return key
    return None

def value(account: dict, logical_name: str, default=""):
    key = actual_key(account, logical_name)
    return account.get(key, default) if key else default

def match_score(web: dict, account: dict) -> tuple[float, dict]:
    web_name = normalize_name(web.get("name"))
    crm_name = normalize_name(value(account, "name"))
    name_score = ratio(web_name, crm_name) if web_name and crm_name else 0

    web_addr = normalize_text(web.get("address"))
    crm_addr = normalize_text(value(account, "address"))
    address_score = ratio(web_addr, crm_addr) if web_addr and crm_addr else 0

    web_zip = normalize_zip(web.get("zip"))
    crm_zip = normalize_zip(value(account, "zip"))
    zip_exact = bool(web_zip and crm_zip and web_zip == crm_zip)

    city_exact = (
        normalize_text(web.get("city")) != ""
        and normalize_text(web.get("city")) == normalize_text(value(account, "city"))
    )
    state_exact = (
        normalize_text(web.get("state")) != ""
        and normalize_text(web.get("state")) == normalize_text(value(account, "state"))
    )
    street_num_exact = (
        street_number(web.get("address"))
        and street_number(web.get("address")) == street_number(value(account, "address"))
    )

    # Weighted for real CRM reconciliation: address/zip are stronger than branding.
    score = (
        0.28 * name_score
        + 0.32 * address_score
        + 18 * int(zip_exact)
        + 8 * int(city_exact)
        + 5 * int(state_exact)
        + 9 * int(bool(street_num_exact))
    )
    score = min(100.0, score)

    evidence = {
        "name_similarity": round(name_score, 1),
        "address_similarity": round(address_score, 1),
        "zip_exact": zip_exact,
        "city_exact": city_exact,
        "state_exact": state_exact,
        "street_number_exact": bool(street_num_exact),
    }
    return round(score, 1), evidence

def rank_matches(web: dict, accounts: list[dict]) -> list[dict]:
    ranked = []
    for account in accounts:
        score, evidence = match_score(web, account)
        ranked.append({
            "account": account,
            "score": score,
            "evidence": evidence,
        })
    return sorted(ranked, key=lambda x: x["score"], reverse=True)
