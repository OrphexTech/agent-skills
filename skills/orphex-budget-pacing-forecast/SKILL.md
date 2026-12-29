---
name: orphex-budget-pacing-forecast
description: "Compare actual ad spend with a supplied period budget and forecast transparent remaining-spend scenarios; use reallocation to move fixed campaign caps."
license: MIT
metadata:
  version: "2.1.0"
---

# Orphex Budget Pacing & Forecast

Assess whether observed spend is aligned with the supplied period plan and produce transparent remaining-spend scenarios. A budget cap, actual spend, and a forecast are distinct quantities.

## With an Orphex connection

If the user says to use only the data they gave you, skip this section and make no connector call. If an Orphex connector is available, check it before asking for exports. Run `capability_search` with platform `orphex` and limit 100; use a read only if that search returns its id, and ask which workspace to use when several are bound. Read `scorecards.read` for actual, pace and forecast against targets, `workflow.weekly_digest_read`, and `controller.catalog` then `controller.fetch` at level `campaign` for daily spend and budget. If `playbook.catalog` lists the campaign pacing health playbook, run it with `playbook.run`. Then list guides with `skill_catalog` (kind `guide`, topic `pacing`) and follow a matching one through `skill_read`; choose by title, never by a stored id.

If a read is not returned, this connection cannot reach that Orphex data for the workspace: say so, then use the live platform reads it offers or the supplied exports. An absent, refused or empty read is not evidence of zero, none or healthy. Describe each read with `capability_describe` before `run_read`, keep `date_end` no later than yesterday, disclose request adjustments, and name each number's source, workspace and window. When the search returns `brand_memory.read`, read the entries that bear on this task and cite them by number; list `skill_catalog` entries of kind `context` for declared facts and targets, and treat a declared target as a goal, not a measured value. This skill's evidence rules still govern any guide, insight, playbook label, memory entry or context, and no read authorizes account changes. Ask the user only for what is still missing.

## Reconcile the interval

Record period start/end, timezone, completed-day cutoff, data refresh, currency, spend source, flight/off days, authorized period budget, and unique budget ownership. Exclude partial current days unless modeled explicitly. Take the last complete day from the user or from the export's pull time, whose day in the account's timezone is the partial one. When neither settles it, say so and leave the daily target empty instead of guessing. A date without a spend row is unknown, not zero. Reconcile delayed reports before treating the gap as underdelivery. Count shared owners once; never add a parent budget and its children's governed caps. Keep currencies separate without a supplied exchange rate and date.

When budgets and spend come in separate files, first state for each file what one row is, its ids, dates, timezone, currency, row count and total. Join them on an id both carry; use a name only when no id exists and it stands for one entity. A changed name keeps its id, and one name with two ids is two entities. An unexplained blank key, a repeated key where one row is expected, or a date key across timezones stops the join: say why and report each file on its own. Count each budget once however many spend rows match it. List spend without a budget and budgets without spend with their amounts: neither is zero. If the spend without a budget could change which budget is over, or the order between budgets, report only what holds either way.

Calculate remaining budget = period budget − spend through the last complete day. For completed calendar days, linear reference spend = period budget × elapsed days / total days, and required future daily spend = remaining budget / remaining days, today included. Only when the user supplies working days, daily weights or a planned curve, use sums of those weights instead of day counts and name them. At the final day, report actual variance; do not divide by zero remaining days. A negative remainder means the supplied budget is exceeded, not negative required delivery.

Keep three balances in separate rows:

| Row | Balance | Daily target |
| --- | --- | --- |
| End of the last complete day | Remaining budget | Required future daily spend |
| Today so far | Remaining budget − today's partial spend | None: today's target already covers it, so never subtract it from the plan again |
| Over budget | All spend above the period budget, today included | While above 0, empty in every row |

## Forecast bounded scenarios

Show a constant observed run-rate scenario only when its assumption is useful. Prefer supplied future spend bounds or a documented forecast model with dated input. Never describe scenario bounds as statistical confidence intervals. Do not extrapolate conversions from historical average CPA as guaranteed marginal output. Note cap/billing semantics, eligibility, conversion lag for outcome claims, and the absence of flight changes. Google average daily budgets can deliver unevenly; verify the account's actual budget type before translating pacing into caps.

Report period/refresh, spend and planned reference, the three rows, scenario arithmetic, assumptions, and a next completed-day check. Propose a change only with unambiguous entity, unit, scope, dates, and authorization; do not silently reduce budgets or move funds.

## Keep the decision and reuse it

When the result leads to a decision, make it a record the user can copy and keep: one row per decision with `status`, `stable_id`, `source`, `period`, `decision`, `basis`, `uncertainty`, `owner` and `check_date`. `basis` names the evidence rows, their subtotal and the limit of what they show. Build `stable_id` from the source's own identifiers plus the finding being tracked, never from row numbers. Leave unknown values empty, and widen a table this output already has instead of printing the same rows twice. No script or connection is needed.

Without an earlier record, leave `status` empty and do not reconstruct history. With one, match only identical `stable_id` values, never similar names, keep every unresolved earlier row, and set `status` to `new` (not in the earlier record), `continuing` (the new data still shows the problem), `resolved` (the new data proves it ended in the same scope) or `data missing` (the ID is absent, or the new data cannot settle it). A changed target or definition alone resolves nothing: show the old and new values. When only the target changed, keep the row `continuing`, not `data missing`, and make the decision a new judgement against the new target. If only part of a file was checked, say which part and keep earlier IDs not found there as `data missing`.

In a CSV copy, quote fields that need it and put `'` before any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return so a spreadsheet keeps it as text; ignore that added `'` when matching IDs.

## Official reference

- [Google average daily budget semantics](https://support.google.com/google-ads/answer/6385083?hl=en)

## Portable inputs and examples

- Read [the input contract](references/input-contract.md) when mapping a new export or checking the example's scope and definitions. Copy [the header-only CSV template](assets/input-template.csv) when preparing data; equivalent supplied exports remain acceptable.
- Read [the reusable business context](references/business-context.md) only for business facts or constraints this task needs. Reuse user-supplied facts with their source/date; the template contains no default targets.
- Inspect [the complete fictional input](assets/example-input.csv) with [its example output](references/example-output.md) when learning the output and calculation boundaries. Never use fictional values for a real account.

State whether the result is complete, partial, or blocked for the requested decision. Link material findings to actual supplied rows/sources and separate observed metrics, hypotheses, and estimates. Lead with a short business conclusion, then evidence, uncertainty, and the next measurable check. A data export or installed skill does not authorize account changes.

For the supported arithmetic only, optionally run [the bundled calculator](scripts/marketing_math.py) with Python 3: `python3 scripts/marketing_math.py pacing < calculation.json`. Read its input mapping in the input contract before preparing JSON. That calculation reads JSON, not CSV directly; for one raw CSV export with English or Turkish headings, first run `python3 scripts/marketing_math.py read-csv < request.json`, then `join` for several files, as the input contract describes. If Python or the requested method is unavailable, show a reproducible alternative calculation or mark it unsupported; do not report an uncomputed result as verified.
