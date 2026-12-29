---
name: orphex-product-profitability-review
description: "Review product advertising economics using aligned net revenue, returns, and explicit variable costs; distinguish contribution from gross ROAS and company profit."
license: MIT
metadata:
  version: "2.1.0"
---

# Orphex Product Profitability Review

Assess product-level contribution under the user's supplied cost and revenue definitions. Do not equate attributed gross revenue with profit or assume a universal margin.

## With an Orphex connection

If the user says to use only the data they gave you, skip this section and make no connector call. If an Orphex connector is available, check it before asking for exports. Run `capability_search` with platform `orphex` and limit 100; use a read only if that search returns its id, and ask which workspace to use when several are bound. Read `controller.catalog` then `controller.fetch` at level `product` for ad cost and attributed revenue; returns and variable costs still come from the user. Then list guides with `skill_catalog` (kind `guide`, topic `measurement`) and follow a matching one through `skill_read`; choose by title, never by a stored id.

If a read is not returned, this connection cannot reach that Orphex data for the workspace: say so, then use the live platform reads it offers or the supplied exports. An absent, refused or empty read is not evidence of zero, none or healthy. Describe each read with `capability_describe` before `run_read`, keep `date_end` no later than yesterday, disclose request adjustments, and name each number's source, workspace and window. When the search returns `brand_memory.read`, read the entries that bear on this task and cite them by number; list `skill_catalog` entries of kind `context` for declared facts and targets, and treat a declared target as a goal, not a measured value. This skill's evidence rules still govern any guide, insight, playbook label, memory entry or context, and no read authorizes account changes. Ask the user only for what is still missing.

## Reconcile economic scope

Align order/acquisition cohort, product/variant, currency, tax/shipping convention, returns maturity, discounts, refunded revenue, recognized/recovered COGS, fulfilment, payment fees and advertising allocation. Identify whether revenue is already net of discounts/refunds and whether COGS already includes other expenses. Subtract each economic cost once. When an invoice, ledger or file total is supplied, compare it with the sum of the products. A refund, cost or shared advertising amount that no product carries stays on its own line; never spread it by revenue or ROAS without a supplied, documented allocation. The source total already contains the product amounts, so subtract only the difference. If the products exceed the source total, report a duplicate or scope mismatch instead of a combined total. Keep overhead separate.

When sales, costs and ads come in separate files, first state for each file what one row is, its ids, dates, timezone, currency, row count and totals. Join them on the product or variant id; use a name only when no id exists and it stands for one product. A changed name keeps its id, and one name with two ids is two products. An unexplained blank key, a repeated key where one row is expected, or a date key across timezones stops the join: say why and report each file on its own. Count each amount once per product however many rows match it, report the match rate both ways with the unmatched rows and their amounts, and never let a blank replace a value.

Use totals for the same scope and horizon. Under the explicit component contract: net revenue = gross revenue − discounts − refunds; contribution before ads = net revenue − distinct COGS − fulfilment − payment fees; contribution after ads = contribution before ads − allocated ad spend. Negative net revenue or contribution can be real; report it with its definition. A missing cost is unknown, not zero: list it, keep the figures that do not need it, and leave that product's contribution and the total empty. A gross-revenue field already net of refunds must be normalized before using the helper, with the transformation documented.

Show gross ROAS (gross revenue / ads) and net ROAS (net revenue / ads) side by side under those names. Contribution break-even net ROAS = net revenue / pre-ad contribution only for positive net revenue and positive pre-ad contribution under stable observed cost mix. Zero/negative contribution does not have a meaningful positive advertising break-even ratio. Missing/zero ad spend makes ROAS unavailable. These are descriptive cost identities, not marginal response forecasts or target bids.

## Recommend economic checks

Rank material adverse contribution, uncertain allocations, immature returns and cost gaps. Order products only where the order holds even if the whole unallocated amount belonged to one of them; a product with a missing cost has no place in the order. Identify whether a recommendation concerns ad allocation, merchandising, stock, pricing, returns or feed health; do not prescribe an unrequested price change. Repeat-customer value needs a separate supported cohort analysis. Report one table per currency with a row for each product, the product total and, when a source total is supplied, the unallocated line and the source total. Its columns are gross and net revenue, contribution before and after ads, ads, gross and net ROAS, and break-even net ROAS. Add the missing-cost list, explicit cost inclusions, missing overhead/future value, and a bounded next check. No company net-profit or causal incrementality claim follows from allocated contribution alone.

## Keep the decision and reuse it

When the result leads to a decision, make it a record the user can copy and keep: one row per decision with `status`, `stable_id`, `source`, `period`, `decision`, `basis`, `uncertainty`, `owner` and `check_date`. `basis` names the evidence rows, their subtotal and the limit of what they show. Build `stable_id` from the source's own identifiers plus the finding being tracked, never from row numbers. Leave unknown values empty, and widen a table this output already has instead of printing the same rows twice. No script or connection is needed.

Without an earlier record, leave `status` empty and do not reconstruct history. With one, match only identical `stable_id` values, never similar names, keep every unresolved earlier row, and set `status` to `new` (not in the earlier record), `continuing` (the new data still shows the problem), `resolved` (the new data proves it ended in the same scope) or `data missing` (the ID is absent, or the new data cannot settle it). A changed target or definition alone resolves nothing: show the old and new values. When only the target changed, keep the row `continuing`, not `data missing`, and make the decision a new judgement against the new target. If only part of a file was checked, say which part and keep earlier IDs not found there as `data missing`.

In a CSV copy, quote fields that need it and put `'` before any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return so a spreadsheet keeps it as text; ignore that added `'` when matching IDs.

## Portable inputs and examples

- Read [the input contract](references/input-contract.md) when mapping a new export or checking the example's scope and definitions. Copy [the header-only CSV template](assets/input-template.csv) when preparing data; equivalent supplied exports remain acceptable.
- Read [the reusable business context](references/business-context.md) only for business facts or constraints this task needs. Reuse user-supplied facts with their source/date; the template contains no default targets.
- Inspect [the complete fictional input](assets/example-input.csv) with [its example output](references/example-output.md) when learning the output and calculation boundaries. Never use fictional values for a real account.

State whether the result is complete, partial, or blocked for the requested decision. Link material findings to actual supplied rows/sources and separate observed metrics, hypotheses, and estimates. Lead with a short business conclusion, then evidence, uncertainty, and the next measurable check. A data export or installed skill does not authorize account changes.

For the supported arithmetic only, optionally run [the bundled calculator](scripts/marketing_math.py) with Python 3: `python3 scripts/marketing_math.py profitability < calculation.json`. Read its input mapping in the input contract before preparing JSON. That calculation reads JSON, not CSV directly; for one raw CSV export with English or Turkish headings, first run `python3 scripts/marketing_math.py read-csv < request.json`, then `join` for several files, as the input contract describes. If Python or the requested method is unavailable, show a reproducible alternative calculation or mark it unsupported; do not report an uncomputed result as verified.
