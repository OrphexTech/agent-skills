---
name: orphex-lead-quality-crm-feedback-review
description: "Compare campaign lead cost with matched CRM qualification and sales outcomes, accounting for cohort maturity, stage definitions, and join coverage."
license: MIT
metadata:
  version: "2.1.0"
---

# Orphex Lead Quality & CRM Feedback Review

Assess whether acquisition produces the business's defined qualified leads, opportunities, and customers. Analyze the supplied CRM evidence without converting unmatched outcomes into failures or successes.

Unequal coverage may distort a comparison, but it does not establish that any portion of an observed rate or cost gap is a coverage artifact. Do not describe the gap as partly driven by observing less of a cohort without actual missing-outcome evidence; all unmatched leads could have no qualifying outcome. State the possible bias and unknown contribution consistently. When applicable, show the full-cohort outcome bounds and the corresponding cost-per-outcome range from known versus maximally qualifying unmatched leads, rather than causally explaining the observed cost difference from coverage alone.

## With an Orphex connection

If the user says to use only the data they gave you, skip this section and make no connector call. If an Orphex connector is available, check it before asking for exports. Run `capability_search` with platform `orphex` and limit 100; use a read only if that search returns its id, and ask which workspace to use when several are bound. Read `controller.catalog` then `controller.fetch` at level `campaign` for cohort spend and platform-credited leads. For the lead conversion setup and the offline feedback path, run `capability_search` with platform `google` and use `platform_actions.conversion_actions_read` and `platform_actions.conversion_upload_diagnostics_read` only when that search returns them. Qualification, opportunity and won outcomes still come from the user's CRM evidence. Then list guides with `skill_catalog` (kind `guide`, topic `measurement`) and follow a matching one through `skill_read`; choose by title, never by a stored id.

If a read is not returned, this connection cannot reach that Orphex data for the workspace: say so, then use the live platform reads it offers or the supplied exports. An absent, refused or empty read is not evidence of zero, none or healthy. Describe each read with `capability_describe` before `run_read`, keep `date_end` no later than yesterday, disclose request adjustments, and name each number's source, workspace and window. When the search returns `brand_memory.read`, read the entries that bear on this task and cite them by number; list `skill_catalog` entries of kind `context` for declared facts and targets, and treat a declared target as a goal, not a measured value. This skill's evidence rules still govern any guide, insight, playbook label, memory entry or context, and no read authorizes account changes. Ask the user only for what is still missing.

## Establish the cohort and join

Use lead-created or another explicitly supplied acquisition cohort, with campaign scope, spend, attribution rule, stage definitions, snapshot time, follow-up horizon, currency, and unique identity/count rules. Distinguish unique source leads from fractional platform attribution credits; the latter cannot be used as a person-matching denominator. Use aggregate evidence or authorized pseudonymous joins. Do not request raw emails, phone numbers, or upload identities just to run this analysis.

When ads and CRM data come in separate files, first state for each file what one row is, its ids, dates, timezone, currency, event definition, row count and money total. Join them on the campaign id; use a name only when no id exists and it stands for one campaign. A changed name keeps its id, and one name with two ids is two campaigns. An unexplained blank key, a repeated key where one row is expected, or a date key across timezones stops the join: say why and report each file on its own. Count spend once per campaign however many CRM stage rows match it. Keep overlapping stages and cancelled sales on their own lines, and list the unmatched rows of both files with their amounts.

Validate deduplication, one-to-many opportunity/customer relationships, reopened/lost statuses, and stage nesting. Calculate join coverage = unique matched origin leads / eligible unique origin leads. Then report qualified / matched, won / matched, and observed qualified or won / all origin leads separately. Unmatched leads have unknown downstream outcomes; matched-only rates can be selection-biased. Do not extrapolate their rate to the full cohort without an explicit supported missingness model.

Join coverage measures how much of the cohort is observed, not the direction or magnitude of selection bias. Do not claim that a coverage gap drives most of a quality difference without supporting evidence. Higher or equal coverage does not make missing outcomes ignorable or matched cohorts exchangeable, and no universal coverage cutoff establishes an actionable winner. After a revised join, recompute observed denominators, rates, and worst-case bounds for unmatched outcomes; recheck stage definitions and follow-up comparability. Scope any ranking to the exact metric: disjoint valid worst-case bounds can establish a full-cohort qualification-rate ordering without a missingness model, but not a cost, marginal-return, or budget winner; a cost-per-outcome order needs its own disjoint bounds. If those bounds overlap, keep that ordering unresolved unless additional evidence or a justified missingness model supports it; a maintained matched-only rate is not proof of cohort superiority.

Align cohorts by the same elapsed follow-up and stage snapshot, not only the same calendar week. Recent leads can remain unresolved. Use cohort acquisition spend for observed cost per qualified/won outcome; report incomplete coverage, delayed stages, and current snapshot effects. Closed-won value, recognized revenue, cash collected, and contribution are different metrics. Zero won counts give an unavailable cost per won, not zero.

## Recommend a feedback improvement

Prioritize definition, identity, coverage, and import-lag gaps before shifting budget or bidding goals. If an offline/enhanced conversion path is requested, verify current consent, supported identifiers, deduplication, timestamps, goal mapping, and authorized write scope. Deliver the cohort table, observed economics, coverage/maturity limitations, and a bounded next reconciliation or experiment. A matched attribution relation is not causal acquisition lift.

## Keep the decision and reuse it

When the result leads to a decision, make it a record the user can copy and keep: one row per decision with `status`, `stable_id`, `source`, `period`, `decision`, `basis`, `uncertainty`, `owner` and `check_date`. `basis` names the evidence rows, their subtotal and the limit of what they show. Build `stable_id` from the source's own identifiers plus the finding being tracked, never from row numbers. Leave unknown values empty, and widen a table this output already has instead of printing the same rows twice. No script or connection is needed.

Without an earlier record, leave `status` empty and do not reconstruct history. With one, match only identical `stable_id` values, never similar names, keep every unresolved earlier row, and set `status` to `new` (not in the earlier record), `continuing` (the new data still shows the problem), `resolved` (the new data proves it ended in the same scope) or `data missing` (the ID is absent, or the new data cannot settle it). A changed target or definition alone resolves nothing: show the old and new values. When only the target changed, keep the row `continuing`, not `data missing`, and make the decision a new judgement against the new target. If only part of a file was checked, say which part and keep earlier IDs not found there as `data missing`.

In a CSV copy, quote fields that need it and put `'` before any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return so a spreadsheet keeps it as text; ignore that added `'` when matching IDs.

## Official reference

- [Google enhanced conversions for leads](https://support.google.com/google-ads/answer/15713840?hl=en)

## Portable inputs and examples

- Read [the input contract](references/input-contract.md) when mapping a new export or checking the example's scope and definitions. Copy [the header-only CSV template](assets/input-template.csv) when preparing data; equivalent supplied exports remain acceptable.
- Read [the reusable business context](references/business-context.md) only for business facts or constraints this task needs. Reuse user-supplied facts with their source/date; the template contains no default targets.
- Inspect [the complete fictional input](assets/example-input.csv) with [its example output](references/example-output.md) when learning the output and calculation boundaries. Never use fictional values for a real account.

State whether the result is complete, partial, or blocked for the requested decision. Link material findings to actual supplied rows/sources and separate observed metrics, hypotheses, and estimates. Lead with a short business conclusion, then evidence, uncertainty, and the next measurable check. A data export or installed skill does not authorize account changes.

For the supported arithmetic only, optionally run [the bundled calculator](scripts/marketing_math.py) with Python 3: `python3 scripts/marketing_math.py weighted-ratio < calculation.json`. Read its input mapping in the input contract before preparing JSON. That calculation reads JSON, not CSV directly; for a raw CSV export with English or Turkish headings, first run `python3 scripts/marketing_math.py read-csv < request.json`, then `join` for several files, as the input contract describes. If Python or the requested method is unavailable, show a reproducible alternative calculation or mark it unsupported; do not report an uncomputed result as verified.
