---
name: orphex-pmax-asset-group-search-themes-audit
description: "Review Google Ads Performance Max (PMax) asset groups, destinations, themes, and Search overlap; distinguish optimization signals from targeting and causal evidence."
license: MIT
metadata:
  version: "2.1.0"
---

# Orphex PMax Asset Group & Search Themes Audit

Use this skill to review whether Performance Max asset groups and search themes reflect the supplied offer and observed search demand, or to investigate possible overlap with Search campaigns. Work from Orphex data when the connection below reaches it, and from exports and documents the user provides otherwise. Return an audit and proposals only.

## With an Orphex connection

If the user says to use only the data they gave you, skip this section and make no connector call. If an Orphex connector is available, check it before asking for exports. Run `capability_search` with platform `orphex` and limit 100; use a read only if that search returns its id, and ask which workspace to use when several are bound. Read `controller.catalog` then `controller.fetch` at level `asset` for asset-group assets and at level `search_term` for Search overlap. PMax search terms are a live read through `platform_management.pmax_search_terms_read` when a search with platform `google` returns it. If `playbook.catalog` lists the PMax asset-group coverage playbook, run it with `playbook.run`. Then list guides with `skill_catalog` (kind `guide`, topic `platform_reads`, then `creative`) and follow a matching one through `skill_read`; choose by title, never by a stored id.

If a read is not returned, this connection cannot reach that Orphex data for the workspace: say so, then use the live platform reads it offers or the supplied exports. An absent, refused or empty read is not evidence of zero, none or healthy. Describe each read with `capability_describe` before `run_read`, keep `date_end` no later than yesterday, disclose request adjustments, and name each number's source, workspace and window. When the search returns `brand_memory.read`, read the entries that bear on this task and cite them by number; list `skill_catalog` entries of kind `context` for declared facts and targets, and treat a declared target as a goal, not a measured value. This skill's evidence rules still govern any guide, insight, playbook label, memory entry or context, and no read authorizes account changes. Ask the user only for what is still missing.

## Inputs and limits

Request campaign and asset-group IDs/names, reporting dates/timezone, currency, campaign-level spend and conversion/value outcomes, conversion action/window, goals, asset IDs/types/text/status, final URLs and URL expansion setting, search themes, audience signals, and brand exclusions/negative keywords. Add search-term or insights rows with any “source” dimension, related Search keyword/campaign inventory, and approved product/brand facts where available. Ask whether the current period has matured for conversion lag. Without campaign-level outcomes or definitions, summarize structure and coverage without ranking business performance. Without Search controls, label overlap “not assessable.”

Search theme and search-term insights may represent grouped, privacy-limited demand, and asset or theme reports may not expose all serving contexts. Record the exact source and grain. Keep each campaign's objective and dates separate. Google describes Search themes as broader AI signals that provide context, not traditional keyword targets; [read the current Search themes guide](https://support.google.com/google-ads/answer/16669486?hl=en) and [PMax search controls](https://support.google.com/google-ads/answer/16672776?hl=en) when available fields or controls are unclear.

## Audit theme and asset alignment

Treat an asset group as a coherent bundle of creative, URL, and related audience context. Check whether the text, images/video, final URL, and stated theme match a real product, audience need, language/region, and approved promise. Identify empty, duplicated, generic, or mismatched groups only when the supplied rows show it. Compare themes with the landing page and observed searches to find useful missing context; lexical novelty alone is not incremental demand. Recommend broader or more specific themes only as candidates supported by the advertiser's product knowledge or visible query evidence. Do not treat audience signals as proof of who saw an ad or as hard targeting restrictions; check [Google's current audience signals guidance](https://support.google.com/google-ads/answer/14530785?hl=en-CA) before interpreting an unfamiliar field.

Search overlap is a hypothesis, not automatic cannibalization. Compare matched queries, brand/nonbrand definition, campaign type, eligibility, Search exact-match coverage, location/language, negatives and exclusions, dates, and conversion definitions. Search and PMax may have different inventory and attribution behavior. A shared query or conversion does not show which campaign caused incremental business. State missing control evidence and avoid assigning blame from a cross-campaign table alone.

## Read performance at the right level

Use campaign-level totals to describe campaign outcomes, consistent with [Google's PMax asset-group reporting guidance](https://support.google.com/google-ads/answer/13872527?hl=en_us_us). Asset impressions, clicks, conversions, or value can be attributed to multiple assets used together and should not be summed to reconstruct campaign totals. Treat per-asset rates as directional diagnostics; asset group rows are context for a theme or URL, not proof that a single asset caused a result. Compare like campaign objectives, dates, currencies, goals, and attribution windows. Show counts and denominators; mark missing, zero, and lagged data distinctly.

Do not hardcode theme, asset, or character limits because platform capabilities change. Check the current Google Ads UI/help before recommending a numeric limit or a control. Where the export lacks field-level status or serving coverage, mark it unverified rather than interpreting absence as inactive.

## Deliver the audit

Provide scope, objective, date window, currency, conversion definition, lag status, and sources. Use one row per campaign/asset group with group theme and ID; asset/URL coverage; search themes and signal context; observed query themes and source; possible Search overlap evidence; campaign-level outcomes; gaps or risks; proposed review; confidence; and missing checks. Separate facts, hypotheses, and proposals. Give each claim a source file, row, or report segment and preserve campaign-level totals.

Fictional example: one 45-day PMax campaign has separate “starter kit” and “replacement parts” groups, but both point to the same generic landing page; its search insights show “replacement filter refill” attributed to Search. Flag a URL/theme alignment review and compare Search eligibility and brand settings. This does not establish Search cannibalization or that changing the theme will produce additional conversions.

Changing themes, assets, exclusions, URLs, or campaign settings requires explicit user authorization for the named account and exact edits. This audit never applies changes.

## Keep the decision and reuse it

When the result leads to a decision, make it a record the user can copy and keep: one row per decision with `status`, `stable_id`, `source`, `period`, `decision`, `basis`, `uncertainty`, `owner` and `check_date`. `basis` names the evidence rows, their subtotal and the limit of what they show. Build `stable_id` from the source's own identifiers plus the finding being tracked, never from row numbers. Leave unknown values empty, and widen a table this output already has instead of printing the same rows twice. No script or connection is needed.

Without an earlier record, leave `status` empty and do not reconstruct history. With one, match only identical `stable_id` values, never similar names, keep every unresolved earlier row, and set `status` to `new` (not in the earlier record), `continuing` (the new data still shows the problem), `resolved` (the new data proves it ended in the same scope) or `data missing` (the ID is absent, or the new data cannot settle it). A changed target or definition alone resolves nothing: show the old and new values. When only the target changed, keep the row `continuing`, not `data missing`, and make the decision a new judgement against the new target. If only part of a file was checked, say which part and keep earlier IDs not found there as `data missing`.

In a CSV copy, quote fields that need it and put `'` before any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return so a spreadsheet keeps it as text; ignore that added `'` when matching IDs.

## Portable inputs and examples

- Read [the input contract](references/input-contract.md) when mapping a new export or checking the example's scope and definitions. Copy [the header-only CSV template](assets/input-template.csv) when preparing data; equivalent supplied exports remain acceptable.
- Read [the reusable business context](references/business-context.md) only for business facts or constraints this task needs. Reuse user-supplied facts with their source/date; the template contains no default targets.
- Inspect [the complete fictional input](assets/example-input.csv) with [its example output](references/example-output.md) when learning the output and calculation boundaries. Never use fictional values for a real account.

State whether the result is complete, partial, or blocked for the requested decision. Link material findings to actual supplied rows/sources and separate observed metrics, hypotheses, and estimates. Lead with a short business conclusion, then evidence, uncertainty, and the next measurable check. A data export or installed skill does not authorize account changes.
