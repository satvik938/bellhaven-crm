# Bellhaven CRM Reconciliation — Submission Writeup

## Approach

I treated the Bellhaven website as the current ownership/location reference and
the CRM as the system to reconcile. The pipeline scrapes the community directory
and detail pages, normalizes the identifying fields, ranks CRM candidates using
address, ZIP, city/state, street number, and name evidence, then creates review
proposals rather than writing automatically.

## Human review

No mutation is performed during scraping or matching. Each proposed create,
update, CHOW operation, duplicate classification, or stale-account flag is shown
with its source evidence and exact write payload. A reviewer must explicitly
approve or reject it.

## CHOW handling

For any facility that needs to move parents, I check `lifetime_revenue` and
`outstanding_ar` first. If both indicate revenue history and AR > 0, I preserve
the old billing account, create a new account under the correct parent, and set
`chow_current_account` on the old account. Otherwise I directly re-parent the
existing account.

## Duplicates

When two CRM accounts independently score as extremely strong matches to the
same current website facility, the tool proposes a duplicate action for review.
The losing copy is marked `Inactive`, `duplicate_of_account` points to the
surviving account, and the reasoning is recorded in `note`.

## Missing/stale records

A website location without a reliable CRM match is proposed as a new account.
A CRM account currently under Bellhaven that has no confident website match is
conservatively marked `Needs Review` rather than automatically inactivated,
because website absence can mean sale, closure, renaming, or a matching issue.

## Idempotency

Proposal keys are deterministic hashes of the action, target, facility, and
payload and are unique in SQLite. Approved/rejected identical proposals therefore
are not re-created on a later run. CHOW execution stores the newly created
account ID before linking the old account, reducing duplicate creation risk if a
partial API failure occurs.

## Schedule

The included GitHub Actions workflow runs the proposal-generation pipeline daily.
For this assessment the app itself runs locally.

## Validation performed

- [ ] Confirmed scraper count and manually inspected samples.
- [ ] Confirmed API field names/endpoints in Swagger.
- [ ] Reviewed every high-impact parent/CHOW proposal.
- [ ] Approved correct changes so the CRM end state is corrected.
- [ ] Re-ran the pipeline to verify safe re-runs.
- [ ] Verified final CRM state in the provided CRM browser.

## Actual focused time

Replace this line with your honest time.
