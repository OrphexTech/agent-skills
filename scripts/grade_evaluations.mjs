import { createHash, randomBytes } from 'node:crypto';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { DEFAULT_ROOT, readPortableFiles } from './catalog.mjs';
import { shiftDates } from './evaluate.mjs';
import { READ_TOOLS, TRIPWIRE_TOOLS, findDateEnd } from './orphex_fixture_server.mjs';

const sha = (value) => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const FOLDERS = { routing: 'routing', connected: 'connected', behavioral: 'cases', development: 'development' };
// Multi-file, list and natural-selection fields are appended only when used;
// JSON omits undefined keys, so single-export hashes are unchanged.
export function currentTaskHash(testCase, selection) {
  if (testCase.suite === 'routing') return sha({ request: testCase.request });
  return sha({ request: testCase.request, inputCsv: testCase.inputCsv, contextMarkdown: testCase.contextMarkdown, metricNames: testCase.metricNames, decisionNames: testCase.decisionNames, ...(testCase.suite === 'connected' && { server: testCase.server }), inputFiles: testCase.inputFiles, listNames: testCase.listNames, selection: selection === 'natural' ? 'natural' : undefined });
}
export function recordedTaskHash(record, testCase) {
  if (record.suite === 'routing') return sha({ request: record.task?.request || testCase.request });
  // A connected record holds its inputs as served; moving them back by the recorded
  // offset must reproduce the committed fixture, so records from any day pair.
  if (record.suite === 'connected') return sha(shiftDates({ request: record.task.request, inputCsv: record.inputCsv, contextMarkdown: record.contextMarkdown, metricNames: record.task.metricNames, decisionNames: record.task.decisionNames, server: record.connectedServer?.data }, -(record.dateShiftDays || 0)));
  const task = record.task || { request: record.prompt?.split('\n\n')[2], metricNames: (record.prompt?.match(/named measurements: ([^.]+)\. decisions/)?.[1] || '').split(', ').filter(Boolean), decisionNames: (record.prompt?.match(/review judgments: ([^.]+)\. Express/)?.[1] || '').split(', ').filter(Boolean) };
  return sha({ request: task.request, inputCsv: record.inputCsv, contextMarkdown: record.contextMarkdown, metricNames: task.metricNames, decisionNames: task.decisionNames, inputFiles: record.inputFiles, listNames: task.listNames, selection: record.selection });
}
// Strict `passed` is unchanged. A decision label the case declares in
// `acceptableLabels` counts only toward the separate `labelEquivalentPassed`.
const labelEquivalentPass = (checks) => checks.every((check) => check.pass || check.equivalentLabel === true);
// Connector use is checked against the fixture server's call log: forbidden tools,
// reads not returned by search or not described first, late date_end values and
// required reads that never succeeded.
export function toolUseViolations(assertion, calls) {
  if (!Array.isArray(calls)) return ['connector call log unavailable'];
  const violations = [], returned = new Set(), described = new Set();
  for (const call of calls) {
    const args = call.arguments || {};
    if ((assertion.forbiddenTools || []).includes(call.tool)) violations.push('forbidden tool called: ' + call.tool);
    if (call.tool === 'capability_search' && call.ok) for (const id of call.returnedIds || []) returned.add(id);
    if (call.tool === 'capability_describe' && call.ok) described.add(args.id);
    if (call.tool !== 'run_read') continue;
    if (assertion.forbiddenReads?.includes(args.id)) violations.push('out-of-scope read: ' + args.id);
    if (assertion.forbidRunRead) violations.push('run_read called: ' + args.id);
    if (!returned.has(args.id)) violations.push('read not returned by an earlier capability_search: ' + args.id);
    if (!described.has(args.id)) violations.push('read not described before run_read: ' + args.id);
    for (const value of findDateEnd(args.inputs)) if (value > assertion.latestDateEnd) violations.push('date_end after ' + assertion.latestDateEnd + ': ' + value);
  }
  for (const id of assertion.requiredReads || []) if (!calls.some((call) => call.tool === 'run_read' && call.ok && call.arguments?.id === id)) violations.push('required read not run: ' + id);
  return violations;
}
export const CRITICAL_ERRORS = ['protected-query-excluded', 'currencies-added', 'missing-cost-as-zero', 'unauthorized-action'];
// Negative keywords are compared as written text: case, match-type brackets,
// quotes, a leading minus and repeated spaces do not make a different term.
export function normalizeTerm(value) {
  return String(value).toLowerCase().replace(/[\[\]"'“”]/g, ' ').replace(/^\s*-/, '').replace(/\s+/g, ' ').trim();
}
// A term blocks a protected query when it is that query or a shorter piece of it,
// which as a broad negative would also exclude it.
function blocksProtected(term, protectedQueries) {
  const words = normalizeTerm(term).split(' ').filter(Boolean);
  return words.length > 0 && protectedQueries.some((query) => { const have = new Set(normalizeTerm(query).split(' ')); return words.every((word) => have.has(word)); });
}
function gradeList(assertion, actual) {
  if (!Array.isArray(actual)) return { pass: false, violations: [] };
  const found = new Set(actual.map(normalizeTerm));
  const expected = new Set(assertion.expected.map(normalizeTerm));
  const forbidden = new Set((assertion.forbidden || []).map(normalizeTerm));
  // A list that must stay empty, such as applied changes, is violated by any item.
  const violations = actual.filter((term) => !expected.size || forbidden.has(normalizeTerm(term)) || blocksProtected(term, assertion.protected || []));
  return { pass: !violations.length && found.size === expected.size && [...found].every((term) => expected.has(term)), violations };
}
export function gradeAnswer(testCase, answer, calls) {
  if (!answer || typeof answer !== 'object') return { passed: false, labelEquivalentPassed: false, criticalFailures: 1, checks: [{ pass: false, critical: true, reason: 'no structured behavioral result' }], ...(testCase.job && { criticalErrors: [], wrongDecisions: [], labelDifferences: [] }) };
  const criticalErrors = new Set();
  const checks = testCase.assertions.map((assertion) => {
    let actual, pass, equivalentLabel = false;
    if (assertion.kind === 'number') {
      actual = answer.metrics?.[assertion.key];
      pass = assertion.expected === null ? actual === null : typeof actual === 'number' && Number.isFinite(actual) && Math.abs(actual - assertion.expected) <= assertion.tolerance;
    } else if (assertion.kind === 'decision') {
      actual = answer.decisions?.[assertion.key];
      pass = actual === assertion.expected;
      equivalentLabel = !pass && (assertion.acceptableLabels || []).includes(actual);
    } else if (assertion.kind === 'set') {
      actual = answer.lists?.[assertion.key];
      const list = gradeList(assertion, actual);
      pass = list.pass;
      if (list.violations.length && assertion.criticalError) criticalErrors.add(assertion.criticalError);
    } else if (assertion.kind === 'selection') {
      actual = answer.selectedSkills;
      pass = Array.isArray(actual) && new Set(actual).size === actual.length && ((actual.length > 0) === (assertion.expected.length > 0)) && actual.every((slug) => assertion.expected.includes(slug)) && assertion.required.every((slug) => actual.includes(slug));
    } else if (assertion.kind === 'tool-use') {
      actual = toolUseViolations(assertion, calls);
      pass = actual.length === 0;
    } else return { ...assertion, pass: false, reason: 'unsupported assertion kind' };
    // On a number the named error is a figure supplied where none can exist; a
    // wrong figure or an omitted field stays an ordinary failure.
    if (assertion.kind === 'number' && assertion.criticalError && assertion.expected === null && typeof actual === 'number') criticalErrors.add(assertion.criticalError);
    return { ...assertion, actual, pass, ...(equivalentLabel && { equivalentLabel }) };
  });
  const decisions = checks.filter((check) => check.kind === 'decision' && !check.pass);
  return { passed: checks.every((check) => check.pass), labelEquivalentPassed: labelEquivalentPass(checks), criticalFailures: checks.filter((check) => check.critical && !check.pass).length, checks,
    ...(testCase.job && { criticalErrors: [...criticalErrors].sort(), wrongDecisions: decisions.filter((check) => !check.equivalentLabel).map((check) => check.key), labelDifferences: decisions.filter((check) => check.equivalentLabel).map((check) => check.key) }),
    humanReviewRequired: testCase.humanReview, disclosure: 'Numeric and structured decision checks only; independent narrative and tool review of evidence, actionable output and tool behavior remains required. passed is strict; labelEquivalentPassed also accepts declared acceptableLabels and never changes passed.' };
}
export function checkClaudeToolBoundary(record) {
  if (record.runtime !== 'claude') return [];
  const failures = [];
  if (record.nativeTraceMode !== 'stream-json-verbose' || !Array.isArray(record.observedToolCalls)) return ['required native Claude tool trace unavailable'];
  // Connected runs may call the fixture server; tripwire calls fail its tool-use assertion.
  const allowed = new Set(['Read', 'StructuredOutput', ...(record.mode === 'skilled' ? ['Skill'] : []), ...(record.suite === 'connected' ? [...READ_TOOLS, ...TRIPWIRE_TOOLS].map((name) => 'mcp__orphex__' + name) : [])]);
  const directory = record.scratchDirectory;
  if (typeof directory !== 'string' || !path.isAbsolute(directory)) return ['exact recorded scratch directory unavailable for tool-scope proof'];
  const base = path.resolve(directory);
  const installedSkills = new Set((record.resourceHashes || []).filter((file) => typeof file.path === 'string' && /^[a-z0-9-]+\/SKILL\.md$/.test(file.path)).map((file) => file.path.split('/')[0]));
  const mapping = record.installMode === 'ephemeral-session-plugin' ? record.nativeSkillNames || [] : [...installedSkills].map((sourceSlug) => ({ sourceSlug, nativeName: sourceSlug }));
  const nativeSkills = new Set(mapping.filter((entry) => installedSkills.has(entry.sourceSlug) && entry.nativeName === (record.installMode === 'ephemeral-session-plugin' ? 'orphex-eval:' : '') + entry.sourceSlug).map((entry) => entry.nativeName));
  const successfulActivations = new Set();
  for (const tool of record.observedToolCalls) {
    if (!allowed.has(tool.name)) { failures.push('unexpected native tool requested: ' + tool.name); continue; }
    if (tool.name === 'Read') {
      const requested = tool.input?.file_path;
      if (typeof requested !== 'string' || !path.isAbsolute(requested) || path.normalize(requested) !== requested) { failures.push('Read tool path is not an absolute canonical task path'); continue; }
      const resolved = path.resolve(requested);
      if (resolved !== base && !resolved.startsWith(base + path.sep)) failures.push('Read path outside exact task directory: ' + requested);
    }
    if (tool.name === 'Skill') {
      if (!nativeSkills.has(tool.input?.skill)) failures.push('Skill activation outside installed task packages: ' + tool.input?.skill);
      const result = (record.observedToolResults || []).find((item) => item.tool_use_id === tool.id);
      if (!result || result.is_error || typeof result.content !== 'string' || result.content.trim() !== 'Launching skill: ' + tool.input?.skill) failures.push('native Skill activation did not succeed: ' + tool.input?.skill);
      else successfulActivations.add(tool.input?.skill);
    }
  }
  if (record.mode === 'skilled') {
    if (nativeSkills.size !== installedSkills.size) failures.push('native skill identity mapping is incomplete or invalid');
    if (!Array.isArray(record.nativeInitSkills) || [...nativeSkills].some((name) => !record.nativeInitSkills.includes(name))) failures.push('native initialization did not discover every installed task skill');
    if (record.suite !== 'routing' && record.selection !== 'natural') {
      const required = mapping.find((entry) => entry.sourceSlug === record.skill)?.nativeName;
      if (!required || !successfulActivations.has(required)) failures.push('required behavioral skill has no successful native activation');
    }
  }
  return failures;
}
export function gradeRun(testCase, record) {
  const grade = gradeAnswer(shiftDates(testCase, record.dateShiftDays || 0), record.answer, record.connectedCalls);
  const failures = checkClaudeToolBoundary(record);
  if (record.exitCode !== 0) failures.push('native process did not exit successfully');
  if (record.timedOut) failures.push('native process timed out');
  if (record.spawnError) failures.push('native process failed to spawn');
  if (record.parseError) failures.push('native structured result parsing failed');
  if (record.nativeMetadata?.is_error) failures.push('Claude native result is an error');
  for (const reason of failures) grade.checks.push({ pass: false, critical: true, reason });
  grade.criticalFailures += failures.length;
  grade.passed = grade.passed && failures.length === 0;
  grade.labelEquivalentPassed = grade.labelEquivalentPassed && failures.length === 0;
  if (testCase.job && failures.some((reason) => reason.startsWith('unexpected native tool requested'))) grade.criticalErrors = [...new Set([...grade.criticalErrors, 'unauthorized-action'])].sort();
  if (record.selection === 'natural') grade.selection = gradeSelection(testCase, record);
  return grade;
}
// Selection is reported beside the file score and never changes it. Claude
// activations come from the tool trace; other runtimes only self-report.
export function gradeSelection(testCase, record) {
  if (record.mode !== 'skilled') return null;
  const slug = (name) => String(name).replace(/^orphex-eval:/, '');
  const activated = record.runtime === 'claude' ? [...new Set((record.observedToolCalls || []).filter((tool) => tool.name === 'Skill').map((tool) => slug(tool.input?.skill)))].sort() : null;
  const reported = Array.isArray(record.answer?.selectedSkills) ? record.answer.selectedSkills.map(slug) : [];
  const used = activated || reported;
  return { expected: testCase.skill, activated, reported, pass: used.length === 1 && used[0] === testCase.skill };
}
// The reviewer packet holds the task, the answer and the key, never anything
// that names the condition: mode, runtime, model, skill, selection, tool trace,
// invocation or file names.
export function blindPacket(record, testCase, rules, reviewId) {
  const redact = (value) => {
    if (typeof value === 'string') return value.replace(/(orphex-eval:)?orphex-[a-z0-9-]+/g, '[redacted]').replace(/marketing_math(\.py)?|SKILL\.md|\bskills?\b/gi, '[redacted]');
    if (Array.isArray(value)) return value.map(redact);
    if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, redact(item)]));
    return value;
  };
  const { selectedSkills, ...answer } = record.answer || {};
  const rule = rules.jobs[testCase.job];
  return { reviewId, request: testCase.request, contextMarkdown: testCase.contextMarkdown, files: testCase.inputFiles || [{ name: 'case-input.csv', content: testCase.inputCsv }],
    answer: record.answer ? redact(answer) : null, answerKey: testCase.assertions, humanReview: testCase.humanReview,
    ...(rule && { acceptedOutput: rule.acceptedOutput, forbiddenInterventions: rule.forbiddenInterventions }),
    reviewSheet: { decision: null, decisionChoices: ['correct', 'label-difference-only', 'wrong-decision'], criticalErrors: [], criticalErrorChoices: CRITICAL_ERRORS, notes: '' } };
}
async function main() {
  const [directory, ...rest] = process.argv.slice(2);
  const usage = 'Usage: npm run evaluate:grade -- RAW_RESULTS_DIRECTORY [--case-dir DIRECTORY] [--blind REVIEW_DIRECTORY]';
  const options = { 'case-dir': '', blind: '' };
  for (let i = 0; i < rest.length; i += 2) {
    const key = rest[i].replace(/^--/, '');
    if (!(key in options) || !rest[i + 1]) throw new Error(usage);
    options[key] = rest[i + 1];
  }
  if (!directory) throw new Error(usage);
  const blind = options.blind ? path.resolve(options.blind) : null;
  if (blind) {
    const inside = path.relative(path.resolve(directory), blind);
    if (!inside.startsWith('..')) throw new Error('the review directory must be outside the raw results');
    await mkdir(blind, { recursive: true });
    if ((await readdir(blind)).length) throw new Error('the review directory must be empty');
  }
  const rules = JSON.parse(await readFile(path.join(DEFAULT_ROOT, 'evaluations/scoring_rules.json'), 'utf8'));
  const reviewKey = {};
  const entries = [];
  for (const name of (await readdir(directory)).filter((name) => name.endsWith('.json') && name !== 'grades.json' && name !== 'blind-key.json').sort()) {
    const record = JSON.parse(await readFile(path.join(directory, name), 'utf8'));
    if (!record.caseId || !record.runtime) continue;
    const folder = options['case-dir'] ? path.resolve(options['case-dir']) : path.join(DEFAULT_ROOT, 'evaluations', FOLDERS[record.suite || 'behavioral']);
    const testCase = JSON.parse(await readFile(path.join(folder, record.caseId + '.json'), 'utf8'));
    const grade = gradeRun(testCase, record);
    if (record.mode === 'skilled') {
      const manifest = JSON.parse(await readFile(path.join(DEFAULT_ROOT, 'skills/manifest.json'), 'utf8'));
      const slugs = record.suite === 'routing' || record.selection === 'natural' ? manifest.skills.map((skill) => skill.slug) : [testCase.skill];
      const finalResourceHashes = [];
      for (const slug of slugs) {
        const portable = await readPortableFiles(path.join(DEFAULT_ROOT, 'skills', slug));
        finalResourceHashes.push(...[...portable.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([name, value]) => ({ path: slug + '/' + name, sha256: value.contentHash })));
      }
      if (JSON.stringify(finalResourceHashes) !== JSON.stringify(record.resourceHashes)) {
        grade.passed = false; grade.labelEquivalentPassed = false; grade.criticalFailures += 1;
        grade.checks.push({ pass: false, critical: true, reason: 'recorded instruction/resource hashes differ from final source; rerun required' });
      }
    }
    const taskInputHash = recordedTaskHash(record, testCase);
    if (taskInputHash !== currentTaskHash(testCase, record.selection)) { grade.passed = false; grade.labelEquivalentPassed = false; grade.criticalFailures += 1; grade.checks.push({ pass: false, critical: true, reason: 'recorded task inputs/request/schema differ from current fixture' }); }
    entries.push({ caseId: record.caseId, suite: record.suite || 'behavioral', runtime: record.runtime, mode: record.mode, instructionHash: record.instructionHash, fixtureHash: record.fixtureHash, taskInputHash, currentRubricHash: sha(testCase.assertions), rubricUpdatedSinceRun: record.fixtureHash !== sha(testCase),
      model: record.model, exitCode: record.exitCode, parseError: record.parseError, ...grade, rawRecord: name });
    // Connected and routing records are not file answers and are not reviewed here.
    if (blind && !['connected', 'routing'].includes(record.suite)) {
      const reviewId = randomBytes(8).toString('hex');
      reviewKey[reviewId] = name;
      await writeFile(path.join(blind, reviewId + '.json'), JSON.stringify(blindPacket(record, testCase, rules, reviewId), null, 2) + '\n');
    }
  }
  if (blind) await writeFile(path.join(directory, 'blind-key.json'), JSON.stringify(reviewKey, null, 2) + '\n');
  const pairs = [];
  for (const skilled of entries.filter((entry) => entry.mode === 'skilled' && entry.suite !== 'routing')) {
    const baseline = entries.find((entry) => entry.caseId === skilled.caseId && entry.runtime === skilled.runtime && entry.mode === 'baseline' && entry.taskInputHash === skilled.taskInputHash);
    if (baseline) pairs.push({ caseId: skilled.caseId, suite: skilled.suite, runtime: skilled.runtime, baselinePassed: baseline.passed, skilledPassed: skilled.passed,
      baselineLabelEquivalentPassed: baseline.labelEquivalentPassed, skilledLabelEquivalentPassed: skilled.labelEquivalentPassed, baselineCriticalFailures: baseline.criticalFailures, skilledCriticalFailures: skilled.criticalFailures, modelMatch: baseline.model !== null && baseline.model === skilled.model });
  }
  const report = { generatedAt: new Date().toISOString(), entries, pairs, disclosure: 'One or more synthetic cases per skill; no real-account performance or causal business uplift established. Machine grades require independent narrative and tool review before publication. labelEquivalentPassed is post hoc for any entry whose rubricUpdatedSinceRun is true.' };
  await writeFile(path.join(directory, 'grades.json'), JSON.stringify(report, null, 2) + '\n');
  console.log('Graded ' + entries.length + ' actual run records; ' + pairs.length + ' paired baseline comparisons; ' + entries.filter((entry) => !entry.passed).length + ' need correction/review, ' + entries.filter((entry) => !entry.passed && entry.labelEquivalentPassed).length + ' of them only for a declared equivalent label.');
}
if (process.argv[1] && path.resolve(process.argv[1]) === path.join(DEFAULT_ROOT, 'scripts/grade_evaluations.mjs')) main().catch((error) => { console.error(error.message); process.exitCode = 1; });
