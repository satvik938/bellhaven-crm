# Bellhaven CRM Reconciliation

## What this does

This project compares the current Bellhaven Senior Living website with the CRM sandbox.

1. Scrapes all Bellhaven community pages.
2. Pulls CRM accounts.
3. Matches website facilities to CRM accounts using name/address/ZIP/city/state evidence.
4. Creates proposals for:
   - missing CRM accounts
   - stale names/addresses
   - wrong parent links
   - possible duplicates
   - Bellhaven CRM records that no longer appear on the website
5. Applies the CHOW SOP:
   - if parent is wrong AND lifetime_revenue > 0 AND outstanding_ar > 0,
     preserve the old account, create a new one under Bellhaven, and set
     `chow_current_account` on the old account.
   - otherwise re-parent directly.
6. Displays every proposal in a local human-review app.
7. Writes to the CRM only after an explicit Approve click.
8. Stores proposal decisions in SQLite so rejected/approved identical proposals
   are not proposed again.

## Setup in VS Code / macOS

```bash
mkdir bellhaven-crm
cd bellhaven-crm
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and paste your personal token.

Never commit `.env`.

## First: inspect the CRM schema

```bash
python schema_inspect.py
```

Confirm the account object contains the fields expected by the exercise:
`id`, `name`, `address`, `city`, `state`, `zip`, `parent_id`, `status`,
`note`, `lifetime_revenue`, `outstanding_ar`, `duplicate_of_account`,
and `chow_current_account`.

If the API uses a different ZIP/address key, `matcher.py` already supports
several aliases for reads. Update `create_payload()` in `pipeline.py` if the
POST endpoint expects a different create field name.

Also verify in Swagger that account partial updates use:

```text
PATCH /accounts/{id}
```

If Swagger uses PUT instead, change `CRMClient.update_account()`.

## Test the scraper

```bash
python scraper.py
```

The public website currently advertises 34 communities in its directory, so
your scraper should be in that neighborhood. Inspect all rows, not just the count.

## Generate proposals

```bash
python pipeline.py
```

This does NOT write changes to the CRM. It only creates local review proposals.

## Start the reviewer

```bash
uvicorn app:app --reload
```

Open:

http://127.0.0.1:8000

Inspect evidence and proposed payload for every item. Approve only changes you
can defend.

## Final validation

After approvals:

1. Run `python pipeline.py` again.
2. Re-open the reviewer.
3. Check that already-decided identical proposals did not reappear.
4. Open the provided CRM browser and verify the corrected end state.
5. Pay special attention to CHOW records and duplicate links.
6. Do not leave obvious correct changes sitting pending at submission time.

## Matching philosophy

Address + ZIP are stronger evidence than branding/name because facilities can be
renamed after acquisitions. Low-confidence matches are flagged for human review.

The system is deliberately conservative about CRM accounts that are under
Bellhaven but absent from the website: it proposes `Needs Review` rather than
automatically inactivating them, because absence alone does not prove closure/sale.

## Security

The CRM token is only loaded from `.env` / environment variables.
`.env` is excluded by `.gitignore`.
