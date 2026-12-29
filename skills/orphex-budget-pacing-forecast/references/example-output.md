# Fictional example output

**On the linear reference pace, with a broad supplied spend scenario.** $12,000 of $30,000 is spent (40.00%); 12 of 30 days are complete (40.00%).

| Row | Spend | Balance | Daily target |
| --- | ---: | ---: | --- |
| End of the last complete day, September 12 | $12,000 | $18,000 | $1,000 over 18 days, September 13 included |
| Today so far, September 13 at 06:00 UTC | $150 | $17,850 | None |
| Over budget, today included | $12,150 | $0 over | Not affected |

The $150 already belongs to September 13's $1,000, so the plan stays at $1,000/day and $17,850 is only the live balance. Every calendar day counts the same because no working days or weights were supplied.

Current observed average is $1,000/day. A constant run-rate scenario finishes at $30,000. The supplied future range gives $12,000 + 18×$800 = $26,400 to $12,000 + 18×$1,200 = $33,600: $3,600 below to $3,600 above the budget.

This is a scenario range, not a confidence interval or a promise of delivery. Linear pacing is a reference and can be inappropriate for uneven flights/promotions. Confirm the flight calendar and cap/billing rules before a change proposal. Recheck after the next completed reporting day; no daily caps changed.
