# Fictional example output

The reports differ by 10 Google Ads credits versus GA4 events and 5 GA4 events versus accepted CRM orders, but those differences are not validated duplicate or missing purchases.

| Source | Observed count | Non-comparable feature |
| --- | ---: | --- |
| Google Ads | 100 | Attributed credits by click date with 7-day window |
| GA4 | 90 | Observed purchase event IDs by event date |
| CRM | 85 | Accepted unique orders by order date without ad attribution |

Reconciliation for 2026-09-01/2026-09-07, `purchase` (`paid_order` in the CRM), counts:

| Pair | Observed difference | Explained | Remaining | Not comparable | Label and reason | Next check |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Google Ads − GA4 | 100 − 90 = 10 | | | 10 | Not directly comparable: click date against event date, credits against events | Google Ads conversions by conversion time for the same week |
| GA4 − CRM | 90 − 85 = 5 | | 5 | | Comparable with caveat: both date the purchase itself, but the CRM lists only accepted orders | GA4 transaction IDs and the CRM order list with status |

Nothing is explained: no supplied record shows a cancelled order or one under another date. Google Ads minus CRM is 15, which is the same 10 and 5 again, so it has no line. The number of lost sales is unknown: none of 15, 10 and 5 is evidence of one.

First reconcile event/order mapping, status exclusions, date basis, consent coverage, and attribution. No deduplicated cross-source total exists from aggregate counts; adding them to 275 would triple-count unlike representations. Tracking health remains unknown until aligned diagnostics or an authorized pseudonymous join is supplied. No reporting configuration changed.
