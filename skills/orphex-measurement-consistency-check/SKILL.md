---
name: orphex-measurement-consistency-check
description: "Reconcile event, attribution, date, identity, and revenue definitions across ad platform, analytics, and CRM reports before treating differing totals as tracking failure."
license: MIT
metadata:
  version: "2.1.0"
---

# Orphex Measurement Consistency Check

Compare reports, exports, event dictionaries, and measurement notes from the Orphex connection below when it reaches them, and from the user otherwise. Explain what can and cannot be compared; different totals alone show no tracking defect.

Treat definition differences as untested explanations until supplied aligned records establish their sign and magnitude. A timezone offset or attribution-model label neither predicts which source should be higher nor establishes a date basis; read the report settings. Report the observed ordering separately and keep its cause unresolved: a later caveat does not repair an unsupported expectation in the headline.

## With an Orphex connection

If the user says to use only the data they gave you, skip this section and make no connector call. If an Orphex connector is available, check it before asking for exports. Run `capability_search` with platform `orphex` and limit 100; use a read only if that search returns its id, and ask which workspace to use when several are bound. Read `controller.catalog` then `controller.fetch` for the stored platform figures being reconciled, and `workspace.config_read` for the connected sources. Then list guides with `skill_catalog` (kind `guide`, topic `doctrine`, then `cross_platform` and `measurement`) and follow a matching one through `skill_read`; choose by title, never by a stored id. Read the attribution, aggregation, currency and freshness doctrine before explaining a gap.

If a read is not returned, this connection cannot reach that Orphex data for the workspace: say so, then use the live platform reads it offers or the supplied exports. An absent, refused or empty read is not evidence of zero, none or healthy. Describe each read with `capability_describe` before `run_read`, keep `date_end` no later than yesterday, disclose request adjustments, and name each number's source, workspace and window. When the search returns `brand_memory.read`, read the entries that bear on this task and cite them by number; list `skill_catalog` entries of kind `context` for declared facts and targets, and treat a declared target as a goal, not a measured value. This skill's evidence rules still govern any guide, insight, playbook label, memory entry or context, and no read authorizes account changes. Ask the user only for what is still missing.

## Build a definition map

For each source, record:

- event or metric name and business meaning;
- reporting period, timezone, and whether dates describe event, click, or conversion time;
- population and denominator, including statuses, filters, deduplication, consent, and bot rules;
- attribution model and lookback window;
- currency and any conversion rate or rounding rule;
- identity or join key and whether counts represent events, sessions, people, or accepted records;
- refresh time, late-arriving data behavior, and export time.

Preserve the source's exact labels, then add a plain-language interpretation. Do not silently normalize different events into one metric. Mark a missing field unknown.

## Reconcile in a useful order

First align dates, timezone, currency, and filters; then event and denominator; then attribution, identity, deduplication, and processing delay. Give a percentage gap only on a clear comparison basis with a nonzero reference value.

When separate files share a non-personal id, such as an order id, state each file's row count and money total and check the key before comparing. A blank key, a repeated id where one record is expected, or a date key across timezones or date bases stops the join: say why and report each source on its own. Never join on a name while an id exists: names change and repeat. Report the match rate both ways with the unmatched records and their amounts, count each amount once however many rows match it, and keep cancelled records on their own line. An unmatched record is undetermined, not lost: where the undetermined records could reverse a conclusion, report only the part that holds.

Differences are expected when systems answer different questions, such as attributed conversions, form events, and accepted leads; do not call them lost conversions or a broken pixel without evidence that the definitions should agree. If they agree but values differ, name a specific test: inspect event IDs, replay a supplied sample, compare timestamps, or check a documented filter. Do not invent identifiers, logs, or backend access.

Aggregate differences are net observations, not causal bounds: a lower total can hide duplicates beside missing or filtered records. Aligning one dimension removes only that mismatch; the residual gap isolates no cause while other definitions, populations, or processing states remain unresolved. Mature business outcomes do not prove every import is complete. A check without results rules no cause out.

Equal raw-event and distinct-ID counts establish only identifier uniqueness within the verified scope; records can be missing, or one business event can have two IDs. Require the event grain, identifier meaning, completeness, and deduplication rules before claiming duplicate tracking is absent.

## Recommended output

After the source-definition matrix, give one reconciliation table per period and event, for counts or one currency. Each neighbouring pair of sources (ad platform, analytics, CRM) gets one line, first minus second: pair, observed difference, explained, remaining, not comparable, label and reason, and next check, naming the exact export or record. Every signed amount belongs to exactly one part, and the three parts add up to the observed difference. The outer pair only repeats these lines, so it gets none.

- **Explained**: what supplied records show, such as an order the other source lists as cancelled or under another date, counted once. A definition that could explain a difference is not evidence: leave the part empty.
- **Remaining**: the rest, cause unknown, when both sources count the same action on the same date basis: comparable, or comparable with caveat if a status or filter rule differs.
- **Not comparable**: the whole difference when they do not, or do not say, and no shared id aligns the records. Click dates against transaction dates are not directly comparable; that difference is not a lost order.

When a value is missing or the currencies differ, show both values and no difference. Prioritize unresolved differences by impact and testability.

## Keep the decision and reuse it

When the result leads to a decision, make it a record the user can copy and keep: one row per decision with `status`, `stable_id`, `source`, `period`, `decision`, `basis`, `uncertainty`, `owner` and `check_date`. `basis` names the evidence rows, their subtotal and the limit of what they show. Build `stable_id` from the source's own identifiers plus the finding being tracked, never from row numbers. Leave unknown values empty, and widen a table this output already has instead of printing the same rows twice. No script or connection is needed.

Without an earlier record, leave `status` empty and do not reconstruct history. With one, match only identical `stable_id` values, never similar names, keep every unresolved earlier row, and set `status` to `new` (not in the earlier record), `continuing` (the new data still shows the problem), `resolved` (the new data proves it ended in the same scope) or `data missing` (the ID is absent, or the new data cannot settle it). A changed target or definition alone resolves nothing: show the old and new values. When only the target changed, keep the row `continuing`, not `data missing`, and make the decision a new judgement against the new target. If only part of a file was checked, say which part and keep earlier IDs not found there as `data missing`.

In a CSV copy, quote fields that need it and put `'` before any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return so a spreadsheet keeps it as text; ignore that added `'` when matching IDs.

## Portable inputs and examples

- Read [the input contract](references/input-contract.md) when mapping a new export or checking the example's scope and definitions. Copy [the header-only CSV template](assets/input-template.csv) when preparing data; equivalent supplied exports remain acceptable.
- Read [the reusable business context](references/business-context.md) only for business facts or constraints this task needs. Reuse user-supplied facts with their source/date; the template contains no default targets.
- Inspect [the complete fictional input](assets/example-input.csv) with [its example output](references/example-output.md) when learning the output and calculation boundaries. Never use fictional values for a real account.

State whether the result is complete, partial, or blocked for the requested decision. Link material findings to actual supplied rows/sources and separate observed metrics, hypotheses, and estimates. Lead with a short business conclusion, then evidence, uncertainty, and the next measurable check. A data export or installed skill does not authorize account changes.

With Python 3, [the bundled calculator](scripts/marketing_math.py) joins files on a shared id: `python3 scripts/marketing_math.py join < request.json`, as the input contract shows. Without it, join by hand; do not report an uncomputed result as verified.
