# Fictional example output

| Item/destination | Finding | Next verification |
| --- | --- | --- |
| sku-a / Shopping ads | Reported disapproval plus observed $90 feed / $100 landing price mismatch | Reconcile source-of-truth price and destination/crawl timestamp; correct the authorized feed source, then recheck diagnostics |
| sku-b / Shopping ads | Status says eligible, but supplied stock observations conflict | Verify stock freshness, variant and checkout consistency; eligibility may lag current data |
| sku-c / free listings | No supplied mismatch or diagnostic issue | Preserve this scoped observation; it does not certify all attributes/destinations |

One of three supplied item-destination rows is disapproved (33.33%). One of two Shopping-ad rows is disapproved (50.00%); free listings must not be silently counted as ad eligibility. Historical spend for sku-a is $400 exposure, not lost sales or recoverable revenue. No merchant-wide health guarantee, appeal, product exclusion, or price change was made.

## Compared with the earlier record

Saved on 2026-09-24, fictional, supplied together with the October 1 snapshot:

```csv
status,stable_id,source,period,decision,basis,uncertainty,owner,check_date
,sku-b / Shopping ads / stock_conflict,feed snapshot,2026-09-24,Verify stock,Feed in stock and landing page out of stock,One observation,Feed owner,2026-10-01
,sku-c / free listings / price_mismatch,feed snapshot,2026-09-24,Fix feed price,Feed 70 and landing page 80 USD,One observation,,2026-10-01
,sku-d / Shopping ads / price_mismatch,feed snapshot,2026-09-24,Fix feed price,Feed 40 and landing page 45 USD,One observation,,2026-10-01
```

Record to keep:

```csv
status,stable_id,source,period,decision,basis,uncertainty,owner,check_date
new,sku-a / Shopping ads / price_mismatch,example-input.csv,2026-10-01,Fix the authorized feed source and recheck diagnostics,"'-10 USD feed-to-landing gap (90 vs 100) on the sku-a row; 1 of 2 Shopping ads rows disapproved",Crawl time unknown,,
continuing,sku-b / Shopping ads / stock_conflict,example-input.csv,2026-10-01,Verify stock and checkout,sku-b row: feed in_stock and landing out_of_stock; 1 of 3 rows,Eligibility may lag current data,Feed owner,
resolved,sku-c / free listings / price_mismatch,example-input.csv,2026-10-01,Close this price finding,"sku-c row: same destination is eligible with no issue, feed and landing both 80 USD",Covers this snapshot only,,
data missing,sku-d / Shopping ads / price_mismatch,example-input.csv,2026-10-01,Keep open and request the sku-d row,No sku-d Shopping ads row among the 3 supplied,Current state unknown,,
```

`sku-d` is not called resolved: a missing row proves nothing about the price.
