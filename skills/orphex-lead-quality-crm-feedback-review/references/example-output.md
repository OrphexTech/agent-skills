# Fictional example output

c1 is cheaper on raw leads ($10 versus $20). c2 has the higher qualified rate whatever happened to the unmatched leads; which campaign is cheaper per qualified lead or per won customer, or wins more customers, stays open.

| Campaign | Join coverage | Qualified / matched | Qualified / all origin leads | Cost / observed qualified | Cost / observed won |
| --- | ---: | ---: | ---: | ---: | ---: |
| c1 | 80/100 = 80.00% | 24/80 = 30.00% | 24/100 = 24.00% | $41.67 | $125.00 |
| c2 | 45/50 = 90.00% | 27/45 = 60.00% | 27/50 = 54.00% | $37.04 | $111.11 |

20 of c1's 100 leads and 5 of c2's 50 have no CRM record. Counting first none and then all of them as successes gives the limits:

| Order between campaigns | c1 | c2 | What holds | c1's unmatched leads needed to pass c2, with none of c2's |
| --- | ---: | ---: | --- | --- |
| Qualified / all origin leads | 24.00%–44.00% | 54.00%–64.00% | c2 is ahead | 31, but only 20 are unmatched |
| Cost / qualified | $22.73–$41.67 | $31.25–$37.04 | Open | 4: $1,000 / 28 = $35.71 |
| Won / all origin leads | 8.00%–28.00% | 18.00%–28.00% | Open | 11: 19/100 against 18/100 |
| Cost / won | $35.71–$125.00 | $71.43–$111.11 | Open | 2: $1,000 / 10 = $100.00 |

c2 leads on observed cost per won customer, $111.11 against $125.00. One more won customer among c1's unmatched leads only ties it ($1,000 / 9 = $111.11); two, with none for c2, reverse it. **No budget transfer is proposed.**

The all-origin quality fractions are observed matched outcomes divided by the full origin cohort; they are not complete qualification rates because 20/5 leads are unmatched. Matched-only rates may be selection-biased. Equal 60-day follow-up supports this comparison, but no causal incrementality or complete true won rate is established.

Next: reconcile c1's weaker join coverage and stage definitions before any bidding-goal proposal. Booked won revenue is $8,000/$9,000, not profit. No customer identities uploaded or conversion goals changed.
