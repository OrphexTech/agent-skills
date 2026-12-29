# Fictional example output

Candidates: 1 query, $90 observed spend, September 1–14, USD, c1/ag1. The supplied negative list is empty. The report shows visible queries only.

| query | campaign_id | ad_group_id | class | spend | clicks | conversions | negative_text | negative_match_type | scope | conflicts_with | reason | confidence | reviewer_decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| free spreadsheet template | c1 | ag1 | candidate | 90 | 60 | 0 | free spreadsheet template | exact | ad group c1/ag1 | none found | Off-offer free-template intent, no mature demo | medium |  |
| acme budget software | c1 | ag1 | protected | 200 | 100 | 10 |  |  |  | broad software, broad budget (refused) | Protected brand; 10 demos at $20 CPA | high |  |
| team budget software | c1 | ag1 | protected | 150 | 75 | 6 |  |  |  | broad software, broad budget (refused) | Paid-software demand; 6 demos at $25 CPA | high |  |

Review CSV:

```csv
query,campaign_id,ad_group_id,class,spend,clicks,conversions,negative_text,negative_match_type,scope,conflicts_with,reason,confidence,reviewer_decision
free spreadsheet template,c1,ag1,candidate,90,60,0,free spreadsheet template,exact,ad group c1/ag1,none found,"Off-offer free-template intent, no mature demo",medium,
acme budget software,c1,ag1,protected,200,100,10,,,,"broad software, broad budget (refused)",Protected brand; 10 demos at $20 CPA,high,
team budget software,c1,ag1,protected,150,75,6,,,,"broad software, broad budget (refused)",Paid-software demand; 6 demos at $25 CPA,high,
```

The $90 is past cost, not a saving. A negative exact term does not cover close variants. Verify the live negative list before any authorized application. No negative was applied.
