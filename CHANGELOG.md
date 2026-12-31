# Changelog

## Unreleased source changes

- Publish independent tools only. Schema 3 requires an empty workflow list and supports an exact-commit web snapshot with matching individual ZIPs.
- Limit pacing to explicit scenarios, search cleanup to manual review and budget allocation to simulation. Keep weekly comparison, factual summaries and approved creative drafts separate.

## Skill source update - 2026-12-29

- Pacing reports the amount over budget in `over_budget` and gives no daily target once a budget is overspent.
- The bundled calculator can read one raw CSV export of daily spend, Google Ads search terms or SKU inputs with English or Turkish headings (`read-csv`), and lists every row it leaves out with the reason.
- Every skill describes a portable decision record the user can keep, and how to compare it with a new file as new, continuing, resolved or data missing. A finding whose target alone changed stays continuing and is judged again against the new target. Merchant Feed Health Check shows a worked four-state example.
- Five skills can combine several files on a shared id: budget pacing, search term cleaning, product profitability, lead quality and measurement consistency. The calculator's new `join` counts each amount once, shows match rates and unmatched rows, and stops on an unsafe key; `order-check` reports an order only when unmatched records or unallocated amounts cannot reverse it. `read-csv` also reads budget and lead-quality files.
- Budget pacing reads dated spend rows, keeps the last complete day, today so far and any overspend in separate rows, and uses working days or daily weights only when supplied. It does not guess an unknown cutoff or a missing day.
- Product contribution shows gross and net ROAS side by side, contribution before and after ads and break-even net ROAS. It lists missing costs instead of failing, and keeps refunds and costs that no product carries on their own line.
- Search Term Cleaning sorts queries into candidate, protected and uncertain, with a review CSV and an optional negative keyword list. A conflict check done by hand refuses negatives that block converting or protected queries, and shows how far a shared list reaches.
- Lead Quality & CRM Feedback Review states how many unmatched leads would reverse an open order and proposes no budget transfer while they can. Its input contract shows the example as separate ad and CRM files.
- Measurement Consistency Check gives one reconciliation table per period and event. It separates the difference that supplied records explain, the part that remains and what cannot be compared, and counts each amount once. The skill now carries the calculator, with a `join` request for a shop file and a CRM file.
- Every skill makes no connector call when the user limits it to the data they supplied.
- The skills.sh repository page groups the skills by primary category, and the README links to it.
- Evaluation: several files per case, natural-language skill selection, development cases for budget pacing, search term cleaning and product profitability, fixed scoring rules, blinded review packets and eleven more adversarial cases. No native run is reported for this update.
- Not released: `metadata.version` stays 2.1.0.

## Evaluation harness update - 2026-11-01

- Date each connected-path run to the UTC run date. The harness moves every fixture date and weekday name by the whole-day offset from the fixture's reporting date, records the offset as `dateShiftDays` and starts the runtime with `TZ=UTC`; the grader applies the same offset. Connected records from different days can now be paired, and records without the offset grade as before.
- Fixtures, skill instructions, resources and the package version are unchanged.

## Evaluation rerun - 2026-10-31

- Repeat the native skill-assisted and routing runs on the 2026-10-30 skill source update: 132 supplied-export records on both runtimes, including three runs of each adversarial case. Repeat both connected-path modes on the same day: 72 records. Results, adjudication and a run-date caveat for the connected path are in the evaluation report and the connected-path document; the evidence archive is not yet published.
- Document that connected-path baseline and skill-assisted runs must be paired from the same day.
- Skill instructions, resources and the package version are unchanged.

## Skill source update - 2026-10-30

- Point Impression Share & Auction Insights Review at the `budget` and `brand` guide topics, and let Anomaly Investigation rule out a change through `change_history.read` and the `change_history` guides when the connection returns them.
- Extend the shared connection paragraph in every skill: read brand memory when the search returns it and Knowledge Library `context` entries, cite memory entries by number, and treat a declared target as a goal rather than a measured value.
- Quality Score Reviewer still names no guide topic: no published guide covers Quality Score or its components.
- Fix spacing typos in README.md and docs/AUTHORING.md.
- Not released: `metadata.version` stays 2.1.0. The 2026-10-31 native rerun covers this text on the supplied-export and connected fixture paths. Its fixtures return no brand memory read and no `context` entries, so those two additions are untested.

## Evaluation suite update - 2026-10-30

- Let decision assertions declare `acceptableLabels` and report a separate `labelEquivalentPassed` grade; strict `passed` is unchanged, and the labels declared on ten existing decisions are disclosed in the evaluation report.
- Add eight adversarial behavioral cases for six skills, built on traps their instructions guard against: partial current days, zero remaining days, repeated shared budgets, row-averaged ratios, mixed currencies and modelled Impact Analysis read as measured lift.
- Add a connected-path evaluation: a local fixture MCP server that serves the skills' Orphex read tools from fictional data, refuses write-shaped tripwire tools and logs every call; six scenario fixtures; a `connected` harness suite for both runtimes; and a `tool-use` assertion graded from the call log.
- Skill instructions, resources and the package version are unchanged.
- Run the native matrix against these skill files: 238 supplied-export records on both runtimes, including three runs of each adversarial pair, and 72 connected-path records. Results, adjudication and limits are in the evaluation report and the connected-path document; the evidence archive is not yet published.

## 2.1.0 - 2026-10-25

- Make every skill connection-first: when an Orphex connector reaches the workspace's data, skills use the matching Orphex warehouse or live platform reads, playbooks and Knowledge Library guides before asking for exports, and fall back to supplied exports otherwise. Modelled Impact Analysis and creative attribute reads are described as modelled or associative evidence, not measured lift.
- Move the weekly skills' method paragraphs out of their resources sections; their text is unchanged.
- Name the advertising domain in twenty skill descriptions so general assistants can match requests to them, keeping every trigger distinction between overlapping skills.
- Rewrite every catalog "Try asking" prompt to name the ad platform or domain, the question and the deliverable without naming a data source.
- Repeat the native baseline, skill-assisted and routing runs against the 2.1.0 installed files.

## 2.0.1 - 2026-10-07

- Attach one upload-ready `<slug>.zip` per skill to the release and record its tag-pinned URL, SHA-256 and size in the catalog `download` field, for Claude (Customize › Skills › Upload a skill) and ChatGPT skill upload.
- Skill instructions and resources are unchanged from 2.0.0 apart from `metadata.version`; no new behavioral evaluation is claimed.

## Documentation correction - 2026-10-07

- Disclose optional offline Python calculators and distinguish terminal Claude installation from Claude web chat.
- Correct native evidence screenshot links, disclose the absent earlier capture, and preserve all hash-bound records and original root documents in a supplemental archive.
- Add deterministic correction packaging and integrity tests; keep all 195 installed files and v2.0.0 skill metadata unchanged.
- Document validated-PR and tag protections, future immutable releases, and historical release limitations.

## 2.0.0 - 2026-10-07

- Expand the collection to twenty-nine portable skills with ten growth, experiment, commerce, CRM, and Meta workflows.
- Migrate the manifest and catalog to schema 2 with six job categories, platform and business-type facets, complete fictional examples, explicit CSV inputs, supplementary resource hashes, and three starter bundles.
- Add supplied reusable business context, input templates, optional offline deterministic calculators, and task-specific evidence and approval guidance to every skill.
- Add reproducible native-agent baseline and skill-assisted evaluation fixtures, routing cases, raw-run provenance, strict numerical/decision grading, and independent review requirements. Synthetic runtime tests and distribution checks remain separate from real-account business results.
- Extend installation verification to all portable resource files and bundle commands; reject uncommitted catalog inputs and preserve immutable exact-source provenance.

## 1.1.0 - 2026-10-07

- Add fourteen portable skills for search terms, placements, creative fatigue, quality score, anomaly investigation, account structure, geo and device breakdowns, fixed-total budget reallocation, conversion tracking, weekly summaries, RSA assets, PMax assets and search themes, and auction insights.
- Define required evidence, attribution and reporting limits, domain-specific review methods, and approval boundaries for each task.
- Keep the existing five workflows and publish a manifest-driven nineteen-skill catalog with the same pinned installer and catalog schema.

## 1.0.0 - 2026-10-06

- Add five portable marketing analysis skills for weekly performance, creative signals, budget proposals, landing conversion, and measurement consistency.
- Add a versioned catalog contract, deterministic catalog builder, source validation, install guidance, and CI checks.
- Mark all sample figures and scenarios as fictional; no runtime compatibility claim is made.
