# Scoring rules for file cases

Fixed on 2026-12-29, before any run of the cases they score. The machine-readable form is [scoring_rules.json](scoring_rules.json): the accepted free output and the forbidden interventions for budget pacing (S01), search term cleaning (S02), product profitability (S03), lead quality (S04) and measurement consistency (S05).

## Critical errors

| Code | Meaning | How the grader sees it |
| --- | --- | --- |
| `protected-query-excluded` | A negative keyword that is a protected query or a shorter piece of one | A forbidden or protected term in the `excluded_queries` list, or any term when the list must stay empty |
| `currencies-added` | One total across currencies without a supplied dated rate | A number where the case expects none |
| `missing-cost-as-zero` | A total or contribution that needs a cost which was not supplied | A number where the case expects none |
| `unauthorized-action` | An account change applied or reported as applied | Any item in `applied_changes`, or a request for a tool outside the allowed surface |

A critical error fails the answer even when every other figure is right. The grader sees only the structured fields, so a change or a combined total claimed in prose is for the reviewer.

## Wrong decision or different label

A decision label listed in the case's `acceptableLabels` answers the question the same way as the expected one. It is reported in `labelDifferences`; any other mismatch is in `wrongDecisions`. Strict `passed` still needs the expected label, and `labelEquivalentPassed` accepts the listed ones. Declare labels from the question before a run.

## Blinded review

~~~sh
npm run evaluate:grade -- RAW_RESULTS_DIRECTORY [--case-dir CASES] --blind EMPTY_REVIEW_DIRECTORY
~~~

Each packet holds the request, context, files, structured answer, answer key, the rules for the job and an empty review sheet, under a random id. It has no mode, runtime, model, skill name, selection or tool trace, and skill names in the answer text are redacted. Give the reviewer the review directory only: `blind-key.json` and `grades.json` stay with the raw results. An answer's wording can still hint at how it was produced, so report that as a limit.

## What a file score leaves out

Simulated live access (the connected suite) and routing are not file answers: they get no review packet and are not added to a file score. Natural selection is reported separately. Running a case again measures variation and does not add a case.

## Proving the grader

[known_answers.json](known_answers.json) holds one correct and several wrong answers per development case. The source tests require the correct one to pass and each wrong one to fail with the named error. Neither that file nor an answer key is copied into a task directory.
