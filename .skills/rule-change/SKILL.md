---
name: rule-change
description: How to change a booking or cancellation rule in Sdacha Queue — from a REG-QUEUE-2 clause to code, contract and tests.
triggers:
  - the task changes a booking, cancellation or attendance rule
  - a threshold, refusal code or check order changes in backend/app/rules.py
  - a change to api/openapi.yaml that follows from a reglament clause
checks:
  - python3 tools/check_refs.py
  - npx -y @fission-ai/openspec@2.2.0 validate --all --strict
  - npx -y @redocly/cli@2.85.0 lint api/openapi.yaml
  - cd backend && uv run pytest -q
  - docker run --rm -v "$PWD:/w" -w /w tufin/oasdiff breaking base-openapi.yaml api/openapi.yaml --fail-on ERR
---

# Skill: change a booking rule

## Input

- A clause of the reglament edition in force (`docs/reglament/REG-QUEUE-2.md`, §N.M) or an owner
  decision D-NN from `docs/product/owner-decisions.md`.
- The change spec in `openspec/changes/<id>/`: proposal, spec delta, tasks.
- Check that the source covers the proposed action. If it is missing or conflicts with another
  source, record the gap in the issue and stop for the owner. For a required amendment use
  `requires a reglament change`. Never assign a D-NN to a question or treat a pending delta as approval.

## Window booking availability

For temporary closure, read [PRD section 7](../../docs/product/PRD.md#temporary-closure-of-booking)
and the [review cases](../../design/state-map.md#7-window-booking-review) in the checkout
or through `product://prd` and `design://state-map`.
MCP `task_context` resolves explicit references only. Verify the edition against
`docs/reglament/README.md`. Cancellation (§2.5) would cancel bookings. Keep the two pending
changes about cancellation history and reasons separate.

After owner approval, split `tasks.md` into these dependent steps. In the PR template link each
decision to its scenario, state-map row, API example and test. Have the reviewer verify the links.

1. Write Given/When/Then deltas for `windows` (transitions, roles, visibility, reason, day schedule)
   and `booking` (direct POST, competing refusals, reopen). Carry forward affected scenarios,
   including “Slot booking availability”. Cite the approved basis per requirement.
   Before syncing or archiving, compare the full “Day schedule” requirement with the open
   `day-schedule-shows-cancelled` delta. A MODIFIED block replaces the entire requirement.
   Reconcile stale text with the other author and inspect the resulting diff for lost conditions,
   even when scenario titles match. Keep each proposal's approval separate.
2. Walk both mockups against the state map. Specify the missing data for `listWindows` and the
   teacher's `getDaySchedule` view. Then agree the operations, validation, status codes, error
   basis and examples in OpenAPI. Include the relevant spec delta in the same PR as the contract.
   For a new refusal code, sync the approved scenario to `openspec/specs/` in that PR.
   Write the status and code together in the THEN step, for example `409 TOO_LATE`.
   Bump the version and regenerate the models and client per AGENTS.md.
3. Write failing tests first. Compare GET flags and POST codes for the same actor, state and
   `X-Server-Time` with an eligible assignment. Check the assignment rule separately (§3.2).
   Cover denied roles, invalid reasons, existing bookings and a concurrent close/book in both
   write orders. A student POST after closure must create nothing. Verify a second window is untouched.
4. Review storage constraints and the day schedule query before changing the shared rule.
   Verify reload and reopen through both screens with Vitest and live Playwright. Check an
   eligible booking succeeds while occupied slots, time and no-show restrictions still apply.
   Show that removing the POST guard makes the direct booking test fail.

## Change

- `backend/app/rules.py` — pure rule functions, no database and no clock;
- `backend/tests/test_boundaries.py` — threshold boundaries;
- `api/openapi.yaml` — response shape, refusal code, contract version;
- `frontend/src/view.ts` — a state row per `design/state-map.md`.

## Do not change

- `backend/app/generated/models.py` and `frontend/src/api/schema.d.ts` — generated from the
  contract: `sh backend/scripts/gen.sh` and `npm run gen` in `frontend/`.
- `docs/reglament/**` — the owner changes the reglament.
- Expectations of already written tests.

## Steps

1. Take the reglament edition in force by metadata (`status: active`, `effective_from`), not by the
   highest number: `REG-QUEUE-3` is a draft.
2. Write a given → when → then scenario into the OpenSpec change and cite the reglament clause or
   the D-NN.
3. If the agreed contract requires a new refusal code, add it to `ErrorCode` with its clause or D-NN.
   Order of edits: spec → contract → code.
4. Fix the rule in `backend/app/rules.py`. One function decides, and both the POST and the
   availability flags call it (see `booking_block`). Compare at the same instant, for the same
   actor and an eligible assignment. Only POST knows the selected assignment.
5. For a time threshold, test `backend/tests/test_boundaries.py` with three cases — a second before
   the threshold, exactly at it, a second after. Example: `LEAD_CASES = [(7201, 201), (7200, 201),
   (7199, 409)]`.
6. If the visible slot state changes, fix the state row in `frontend/src/view.ts` per
   `design/state-map.md`.

## Never

- Edit a test expectation to get a green run.
- Change the reglament to fit the code.
- Interpret a disputable rule yourself: stop and ask the owner.
- Hand-edit generated files.
- Say «done» until every command in `checks` has passed.
