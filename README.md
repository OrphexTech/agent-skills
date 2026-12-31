# Orphex Agent Skills

Twenty-nine independent skills for reporting and diagnostics, campaign optimization, creative and messaging, budget and growth, measurement quality, and conversion experiments. The collection supports supplied marketing exports and business context; Orphex MCP is optional: when a connected Orphex connector reaches the workspace's Orphex data, skills with a matching read or guide use it before asking for exports, and fall back to supplied exports when it does not.

Browse the [public directory](https://mcp.orphex.co/skills). Each installed folder includes a CSV template, complete fictional input, input and business-context references, and a worked output. Relevant quantitative skills also include an optional offline Python 3 calculator. Examples are illustrative; they do not represent customer results.

## Start with a task

| Skill | Use it when |
| --- | --- |
| [Account Structure Audit](skills/orphex-account-structure-audit/SKILL.md) | When campaign organization, naming, settings, or shared budget ownership needs a review. |
| [Anomaly Investigation](skills/orphex-anomaly-investigation/SKILL.md) | When an unexpected performance movement needs a ranked investigation. |
| [Bid Strategy & Learning Review](skills/orphex-bid-strategy-learning-review/SKILL.md) | Before changing a Google Ads bid strategy, target, or optimization goal. |
| [Budget Change Proposal](skills/orphex-budget-change-proposal/SKILL.md) | When deciding whether to change the total campaign or portfolio budget. |
| [Budget Pacing & Forecast](skills/orphex-budget-pacing-forecast/SKILL.md) | When checking whether current spend fits a stated period budget. |
| [Budget Allocation Simulator](skills/orphex-campaign-budget-reallocator/SKILL.md) | When you have chosen the allocation and want to check its arithmetic. |
| [Conversion Tracking Health Check](skills/orphex-conversion-tracking-health-check/SKILL.md) | When event configuration or safe diagnostics suggest missing, rejected, or duplicated signals. |
| [Creative Fatigue Detector](skills/orphex-creative-fatigue-detector/SKILL.md) | When a creative trend suggests declining effectiveness and a refresh may be needed. |
| [Creative Signal Review](skills/orphex-creative-signal-review/SKILL.md) | When choosing the next creative test from supplied delivery and outcome evidence. |
| [Creative Test Brief Builder](skills/orphex-creative-test-brief-builder/SKILL.md) | When an approved offer needs two draft treatments and a basic shot list. |
| [Customer Cohort & LTV Review](skills/orphex-customer-cohort-ltv-review/SKILL.md) | When comparing acquired customer value and repeat behavior at the same observed age. |
| [Experiment Planner](skills/orphex-experiment-planner/SKILL.md) | Before launching a test whose business effect, traffic, guardrails, and decision rule need definition. |
| [Experiment Result Reviewer](skills/orphex-experiment-result-reviewer/SKILL.md) | After a supplied experiment has run and mature arm outcomes are available. |
| [Geo & Device Breakdown Analysis](skills/orphex-geo-device-breakdown-analysis/SKILL.md) | When location or device differences need review without conflating separate breakdowns. |
| [Impression Share & Auction Insights Review](skills/orphex-impression-share-auction-insights-review/SKILL.md) | When distinguishing Search delivery loss from budget, rank, and competitor-overlap signals. |
| [Keyword Mining on Search Terms](skills/orphex-keyword-mining-on-search-terms/SKILL.md) | When observed search queries may merit deliberate keyword coverage or a bounded test. |
| [Landing Conversion Review](skills/orphex-landing-conversion-review/SKILL.md) | When a landing page or funnel has observed drop-offs that need diagnostic checks. |
| [Lead Quality & CRM Feedback Review](skills/orphex-lead-quality-crm-feedback-review/SKILL.md) | When low-cost leads need comparison with qualification and closed-won CRM outcomes. |
| [Measurement Consistency Check](skills/orphex-measurement-consistency-check/SKILL.md) | When reports disagree and their event, attribution, date, or identity definitions need reconciliation. |
| [Merchant Feed Health Check](skills/orphex-merchant-feed-health-check/SKILL.md) | When Merchant Center eligibility or feed-versus-site consistency needs a scoped repair queue. |
| [Meta Delivery & Audience Review](skills/orphex-meta-delivery-audience-review/SKILL.md) | When Meta ad-set delivery or audience context needs investigation before account changes. |
| [Placement Cleaning](skills/orphex-placement-cleaning/SKILL.md) | When deciding whether a supplied placement conflicts with suitability rules or warrants an efficiency check. |
| [PMax Asset Group & Search Themes Audit](skills/orphex-pmax-asset-group-search-themes-audit/SKILL.md) | When reviewing PMax group organization, destinations, themes, signals, and Search coverage. |
| [Product Profitability Review](skills/orphex-product-profitability-review/SKILL.md) | When product revenue and advertising returns need reconciliation with returns and variable costs. |
| [Quality Score Reviewer](skills/orphex-quality-score-reviewer/SKILL.md) | When Search keyword diagnostics need prioritized relevance and landing-page checks. |
| [RSA Ad Copy & Asset Review](skills/orphex-rsa-ad-copy-asset-review/SKILL.md) | When RSA claims, asset combinations, or copy proposals need evidence-based review. |
| [Search Term Cleaning](skills/orphex-search-term-cleaning/SKILL.md) | When checking one search term report against supplied protections and an optional negative list. |
| [Weekly Performance Review](skills/orphex-weekly-performance-review/SKILL.md) | When you need a two-period table of what changed by campaign. |
| [Weekly Performance Summarizer](skills/orphex-weekly-performance-summarizer/SKILL.md) | When you already have the weekly numbers or notes and need a concise restatement. |

Choose one question per skill. Supply a file, paste a table or use an authorized read for the relevant inputs. Weekly Performance Review calculates changes. Weekly Performance Summarizer condenses your figures and notes. The budget simulator checks your chosen amounts against constraints.

## Install one skill

Choose a skill in the [directory](https://mcp.orphex.co/skills) and copy its command. Each command pins both the installer and the source. To try the latest source from a terminal, resolve the current commit once and use its full SHA.

~~~sh
repo=https://github.com/OrphexTech/agent-skills
revision=$(git ls-remote "$repo" refs/heads/main | cut -f1)
test -n "$revision" && npx skills@1.7.0 add "$repo/tree/$revision/skills/orphex-weekly-performance-review" --agent codex
~~~

Choose `--agent claude-code` for Claude Code or add `--global` for user scope. For a file upload, download the individual ZIP on the skill page. Keep the complete folder together. [skills.sh](https://www.skills.sh/orphextech/agent-skills) groups tools by topic.

See [installation guidance](docs/INSTALL.md) for verification and removal. A source snapshot can contain changes newer than the last tagged release. Check the commit before comparing files or interpreting historical results.

## Quality and reproducibility

Read the versioned [behavioral evaluation report](evaluations/README.md), [release scope and acceptance stories](docs/QUALITY_PLAN.md), and [authoring contract](docs/AUTHORING.md). Source-format checks, deterministic calculations, full-file installation hashes, native synthetic task behavior and independent review are separate evidence. No real-account business uplift or campaign execution is inferred from a synthetic pass count. The report's [2026-10-30 run](evaluations/README.md#native-run-on-2026-10-30) adds adversarial cases with repeated pairs, and a [fixture-server run](evaluations/CONNECTED_PATH_PLAN.md) tests the connected path. Both were repeated on 2026-10-31 on the current skill files.

The [documentation correction](docs/evidence-corrections.md) supplies a native evidence ZIP with working relative screenshot links, preserves the original documents and all hash-bound records, and explains the historical review's limits. It does not change the installed v2.0.0 skills or claim a new runtime evaluation.

The source uses Node.js 22+ standard libraries without package dependencies. Optional calculator tests require Python 3.

~~~sh
npm test
npm run validate
~~~

Commit final source before building the ignored exact-source catalog:

~~~sh
ORPHEX_SKILLS_SOURCE_SHA=$(git rev-parse HEAD) ORPHEX_SKILLS_INSTALLER_VERSION=1.7.0 npm run build:catalog
~~~

The builder rejects uncommitted catalog input files and preserves exact committed provenance. Use skills CLI 1.7.0 with an exact source commit or a reviewed release tag; v1.1.0 stays available. See the [release process](docs/RELEASING.md) for future immutable publications and the limits of historical asset protection.
