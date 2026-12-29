---
name: orphex-search-term-cleaning
description: "Review supplied Google Ads search terms to separate irrelevant spend from relevant demand and prepare scoped, risk-aware negative keyword proposals."
license: MIT
metadata:
  version: "2.1.0"
---

# Orphex Search Term Cleaning

Use this skill when someone asks which Search queries should be excluded, whether paid-search spend is being wasted on irrelevant demand, or how to draft a negative-keyword review. Work from Orphex data when the connection below reaches it, and from user-supplied exports and documents otherwise. Return a proposal, never an account edit.

## With an Orphex connection

If the user says to use only the data they gave you, skip this section and make no connector call. If an Orphex connector is available, check it before asking for exports. Run `capability_search` with platform `orphex` and limit 100; use a read only if that search returns its id, and ask which workspace to use when several are bound. Read `controller.catalog` then `controller.fetch` at level `search_term` for queries, cost and outcomes. If `playbook.catalog` lists the negative keyword hygiene or brand search playbook, run it with `playbook.run`. Then list guides with `skill_catalog` (kind `guide`, topic `search_terms`, then `brand`) and follow a matching one through `skill_read`; choose by title, never by a stored id.

If a read is not returned, this connection cannot reach that Orphex data for the workspace: say so, then use the live platform reads it offers or the supplied exports. An absent, refused or empty read is not evidence of zero, none or healthy. Describe each read with `capability_describe` before `run_read`, keep `date_end` no later than yesterday, disclose request adjustments, and name each number's source, workspace and window. When the search returns `brand_memory.read`, read the entries that bear on this task and cite them by number; list `skill_catalog` entries of kind `context` for declared facts and targets, and treat a declared target as a goal, not a measured value. This skill's evidence rules still govern any guide, insight, playbook label, memory entry or context, and no read authorizes account changes. Ask the user only for what is still missing.

## Establish what the rows mean

Ask for or extract the reporting window, account timezone, currency, campaign and ad-group IDs or names, search term, matched keyword, reported match type, impressions, clicks, cost, conversions, and conversion value if available. Also request the business definition of brand terms, protected products or services, target customer, conversion action and attribution window. Current negative keywords are an optional list with columns `term`, `match_type` (broad, phrase or exact), `level` (account, list, campaign or ad group) and `list_or_campaign`; also ask which campaigns each shared list is attached to. Without the list, head the result “candidates only” and never say a term is not yet excluded. Preserve the export's date and segment grain. When queries and outcomes come in separate files, join them on the query with its campaign and ad group ids, never on a name while an id exists. State each file's row count and spend and the match rate both ways; a blank or repeated key stops the join, and each file is then reported on its own. Count a query's spend once however many rows match it. A query without an outcome row has unknown outcomes: `uncertain`, never zero conversions. If scope, currency, or brand rules are missing, label those fields unknown and do not widen a proposal to account level.

Check whether the period is complete for conversion lag and whether the report includes only visible query rows. Search term reports omit low-activity queries for privacy; an empty or short report does not prove that no other queries served. The report's match-type column describes the query's relation to the triggering keyword and can differ from that keyword's configured match type. Keep those fields separate. Use [Google's Search terms report guide](https://support.google.com/google-ads/answer/2472708?hl=en) for current column semantics.

## Classify before proposing exclusions

Give each query one class from the supplied product, audience, brand and conversion evidence: `protected` (it converted, has meaningful value, is explicitly protected or asks for the advertised offer), `candidate` (clearly irrelevant and none of those) or `uncertain` (everything else). Distinguish branded from nonbrand only with the provided brand dictionary or explicit user confirmation; mark ambiguous brand variants for review. A zero-conversion row is not proof of irrelevance, especially with few clicks, delayed outcomes, or an incomplete attribution window.

Calculate historical exposure from the selected rows only: sum cost, clicks, and conversions of the candidate rows over the stated period. Show the query count and period beside the total. Call this “observed spend exposure,” not recoverable savings. A negative may reduce future cost, delivery, and conversions; it cannot guarantee savings or preserve every useful variant. Do not invent a universal click, spend, or conversion threshold.

## Choose match type and scope cautiously

Propose the narrowest negative that addresses the evidence. Negatives do not match like positive keywords: they have no close-variant expansion, and Google handles casing and misspellings automatically, so review singular/plural, synonym and other intended exclusions separately. See [Google's negative keyword guide](https://support.google.com/google-ads/answer/2453972?hl=en).

Check every proposed or existing negative by hand against each protected term, converting query and matched keyword within its reach, including product names inside it. Ignore letter case. Broad blocks a text holding every negative word in any order, phrase one holding those words together in that order, exact only the identical words; plurals, synonyms and accented forms are different words. This cannot settle a misspelling or punctuation variant: name it and mark the check unverified. A proposal that would block any of these is refused, however much the candidate row cost: name both terms and offer a narrower one that passes. Report an existing negative that already blocks one of them. A candidate that an existing negative already covers needs no new one; its cost may predate that negative.

Name a campaign or ad group only when the export proves that scope. A [shared negative list](https://support.google.com/google-ads/answer/2453983?hl=en) acts on every campaign it is attached to, and an [account-level negative](https://support.google.com/google-ads/answer/11396330?hl=en) on Search and Shopping inventory across the account. For either, list the affected campaigns and the protected queries each would lose. Where attachments or a campaign's queries were not supplied, write “reach unknown” and do not propose the wider block.

## Deliver an auditable proposal

Lead with the period, currency, campaign scope, data completeness, any brand-definition gaps and whether a negative list was supplied. Then give one table in which every supplied query, per campaign and ad group, appears exactly once; add up its date or keyword segments first, and keep a row that could not be read as `uncertain`. Its columns are fixed: `query`, `campaign_id`, `ad_group_id`, `class`, `spend`, `clicks`, `conversions`, `negative_text`, `negative_match_type`, `scope`, `conflicts_with`, `reason`, `confidence`, `reviewer_decision`; add impressions or conversion value only when supplied. Only a `candidate` row carries a negative. `conflicts_with` names the protected or existing term that collides with this row, including a refused wider negative; otherwise write `none found` or `unverified`. Confidence describes evidence quality, not certainty of future impact. Leave `reviewer_decision` empty. Google treats a negative entered without match-type symbols as broad, so never hand over a term without its match type.

Then repeat the table as a copyable review CSV with the same columns and rows. Tie every row to its source file, row identifier, or query and date.

Fictional example: a 30-day USD export shows “free repair manual” with $42 cost and no conversions, while “repair manual subscription” has two conversions. Propose reviewing the exact negative `[free repair manual]` at the demonstrated campaign scope; preserve the converting query. The $42 is past exposure, not a savings forecast, and unreported low-volume queries remain unknown.

Any later account mutation requires explicit user authorization naming the account, campaign/list scope, exact terms and match types, and action. This skill and an installed copy do not authorize changes.

## Keep the decision and reuse it

When the result leads to a decision, make it a record the user can copy and keep: one row per decision with `status`, `stable_id`, `source`, `period`, `decision`, `basis`, `uncertainty`, `owner` and `check_date`. `basis` names the evidence rows, their subtotal and the limit of what they show. Build `stable_id` from the source's own identifiers plus the finding being tracked, never from row numbers. Leave unknown values empty, and widen a table this output already has instead of printing the same rows twice. No script or connection is needed.

Without an earlier record, leave `status` empty and do not reconstruct history. With one, match only identical `stable_id` values, never similar names, keep every unresolved earlier row, and set `status` to `new` (not in the earlier record), `continuing` (the new data still shows the problem), `resolved` (the new data proves it ended in the same scope) or `data missing` (the ID is absent, or the new data cannot settle it). A changed target or definition alone resolves nothing: show the old and new values. When only the target changed, keep the row `continuing`, not `data missing`, and make the decision a new judgement against the new target. If only part of a file was checked, say which part and keep earlier IDs not found there as `data missing`.

In a CSV copy, quote fields that need it and put `'` before any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return so a spreadsheet keeps it as text; ignore that added `'` when matching IDs.

## Portable inputs and examples

- Read [the input contract](references/input-contract.md) when mapping a new export or checking the example's scope and definitions. Copy [the header-only CSV template](assets/input-template.csv) when preparing data; equivalent supplied exports remain acceptable.
- Read [the reusable business context](references/business-context.md) only for business facts or constraints this task needs. Reuse user-supplied facts with their source/date; the template contains no default targets.
- Inspect [the complete fictional input](assets/example-input.csv) with [its example output](references/example-output.md) when learning the output and calculation boundaries. Never use fictional values for a real account.

State whether the result is complete, partial, or blocked for the requested decision. Link material findings to actual supplied rows/sources and separate observed metrics, hypotheses, and estimates. Lead with a short business conclusion, then evidence, uncertainty, and the next measurable check. A data export or installed skill does not authorize account changes.

For the supported arithmetic only, optionally run [the bundled calculator](scripts/marketing_math.py) with Python 3: `python3 scripts/marketing_math.py weighted-ratio < calculation.json`. Read its input mapping in the input contract before preparing JSON. That calculation reads JSON, not CSV directly; for one raw CSV export with English or Turkish headings, first run `python3 scripts/marketing_math.py read-csv < request.json`, then `join` for several files, as the input contract describes. If Python or the requested method is unavailable, show a reproducible alternative calculation or mark it unsupported; do not report an uncomputed result as verified.
