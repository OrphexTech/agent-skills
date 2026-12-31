# Input contract

Supply current amounts per unique budget owner in a common currency and time unit. Include a fixed total and your scenario. Never use performance data to create a missing scenario.

| Column | Required | Meaning |
| --- | --- | --- |
| `budget_id` | Yes | Unique budget-owning entity; repeat only with identical ownership/cap |
| `campaign_ids` | Yes | Semicolon-separated campaigns affected by that owner |
| `currency` | Yes | ISO currency |
| `current` | Yes | Current cap in the documented unit |
| `floor` | Yes | Lowest permitted proposed cap |
| `ceiling` | Yes | Highest permitted proposed cap |
| `frozen` | Yes | true/false; protected owner cannot move |
| `requested_delta` | No | User-specified signed change. A target split or explicit residual weights in text may replace this column. |

## Complete fictional example context

Daily USD caps total $1,000. The user requested a $50 transfer from b2 to b1 while b3 stays locked. The example CSV shows the changes. Check this exact transfer directly.

## Optional calculator mapping

Send JSON total and budgets with unique id, currency, current, minimum, maximum, weight, frozen. Map CSV budget_id→id, floor→minimum and ceiling→maximum, and collapse identical shared owners first. The calculator requires an explicitly supplied allocation weight for each owner; it is a planning preference, not an efficiency forecast. If those weights were not supplied, validate the requested deltas and bounds directly without inventing a weight. The helper validates bounded fixed-total arithmetic and minor-unit reconciliation for supported currencies; it does not approve changes or predict spend. Independently verify any user-specified proposal against the source bounds. Run `python3 scripts/marketing_math.py reallocate < calculation.json` after preparing the mapped JSON. Preserve source figures and report the method/limitations; the helper never fetches data or applies changes.

The bundled monetary allocation/pacing helper currently supports two-decimal units for USD, EUR, GBP, TRY, CAD, AUD, NZD, SGD and CHF. Other currency precision returns an explicit unsupported-input error; use a verified appropriate minor-unit method rather than coercing JPY or KWD to cents.
