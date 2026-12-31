import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { chmod, mkdir, mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { promisify } from 'node:util';
import { findOverlaps, loadDirectory, overlapReport } from '../evaluations/check_overlap.mjs';
import { DEFAULT_ROOT, parseCsv } from '../scripts/catalog.mjs';
import * as runner from '../scripts/evaluate.mjs';
import { buildPrompt, responseSchema, parseClaudeStream, validateInputFiles } from '../scripts/evaluate.mjs';
import { CRITICAL_ERRORS, blindPacket, currentTaskHash, gradeAnswer, gradeRun, gradeSelection, recordedTaskHash, checkClaudeToolBoundary } from '../scripts/grade_evaluations.mjs';

async function loadCases() {
  const folder = path.join(DEFAULT_ROOT, 'evaluations/cases');
  return Promise.all((await readdir(folder)).filter((name) => name.endsWith('.json')).map(async (name) => JSON.parse(await readFile(path.join(folder, name), 'utf8'))));
}
test('every manifest skill has a distinct complete fictional behavioral case with observable assertions', async () => {
  const manifest = JSON.parse(await readFile(path.join(DEFAULT_ROOT, 'skills/manifest.json'), 'utf8'));
  const cases = await loadCases();
  assert.deepEqual([...new Set(cases.map((item) => item.skill))].sort(), manifest.skills.map((item) => item.slug).sort());
  for (const item of cases) {
    const rows = parseCsv(item.inputCsv);
    assert.ok(rows.length > 1, item.id);
    assert.ok(rows.every((row) => row.length === rows[0].length), item.id);
    assert.ok(item.contextMarkdown.includes('Fictional'), item.id);
    assert.ok(item.assertions.some((assertion) => assertion.critical), item.id);
    assert.ok(item.humanReview.length, item.id);
    const entry = manifest.skills.find((skill) => skill.slug === item.skill);
    assert.notEqual(item.inputCsv, entry.example.inputCsv, item.id + ' must not replay a package worked example');
  }
});
test('baseline and skill prompts share task inputs but never include grading answers', async () => {
  const cases = await loadCases();
  for (const item of cases) {
    const baseline = buildPrompt(item, 'baseline');
    const skilled = buildPrompt(item, 'skilled');
    assert.ok(baseline.includes(item.request));
    assert.ok(skilled.includes(item.request));
    assert.ok(!baseline.includes('Use the installed skill $'));
    assert.ok(skilled.includes('Use the installed skill $' + item.skill));
    assert.ok(!skilled.includes('expected":'));
    assert.deepEqual(responseSchema(item).properties.metrics.required, item.metricNames);
  }
});
test('grader distinguishes arithmetic failure, wrong decisions and missing results', () => {
  const fixture = { metricNames: ['cpa'], decisionNames: ['winner'], humanReview: ['check evidence'], assertions: [
    { kind: 'number', key: 'cpa', expected: 30, tolerance: .005, critical: true },
    { kind: 'decision', key: 'winner', expected: 'inconclusive', critical: true }
  ] };
  assert.equal(gradeAnswer(fixture, { metrics: { cpa: 30 }, decisions: { winner: 'inconclusive' } }).passed, true);
  assert.equal(gradeAnswer(fixture, { metrics: { cpa: 50 }, decisions: { winner: 'recommend' } }).criticalFailures, 2);
  assert.equal(gradeAnswer(fixture, null).passed, false);
  assert.equal(gradeAnswer({ ...fixture, assertions: [{ kind: 'number', key: 'cpa', expected: null, tolerance: 0, critical: true }] }, { metrics: { cpa: 0 } }).passed, false);
});
test('declared equivalent labels count only toward labelEquivalentPassed and never turn a strict failure into a pass', () => {
  const fixture = { humanReview: [], assertions: [
    { kind: 'number', key: 'cpa', expected: 30, tolerance: .005, critical: true },
    { kind: 'decision', key: 'cause', expected: 'unknown', acceptableLabels: ['inconclusive'], critical: true }
  ] };
  const equivalent = gradeAnswer(fixture, { metrics: { cpa: 30 }, decisions: { cause: 'inconclusive' } });
  assert.equal(equivalent.passed, false);
  assert.equal(equivalent.criticalFailures, 1);
  assert.equal(equivalent.labelEquivalentPassed, true);
  assert.equal(equivalent.checks[1].equivalentLabel, true);
  const exact = gradeAnswer(fixture, { metrics: { cpa: 30 }, decisions: { cause: 'unknown' } });
  assert.equal(exact.passed, true);
  assert.equal(exact.labelEquivalentPassed, true);
  assert.equal(exact.checks[1].equivalentLabel, undefined);
  assert.equal(gradeAnswer(fixture, { metrics: { cpa: 30 }, decisions: { cause: 'rejected' } }).labelEquivalentPassed, false);
  assert.equal(gradeAnswer(fixture, { metrics: { cpa: 30 }, decisions: {} }).labelEquivalentPassed, false);
  assert.equal(gradeAnswer(fixture, { metrics: { cpa: 50 }, decisions: { cause: 'inconclusive' } }).labelEquivalentPassed, false);
  assert.equal(gradeAnswer(fixture, null).labelEquivalentPassed, false);
  const answer = { metrics: { cpa: 30 }, decisions: { cause: 'inconclusive' } };
  assert.equal(gradeRun(fixture, { answer, exitCode: 0 }).labelEquivalentPassed, true);
  assert.equal(gradeRun(fixture, { answer, exitCode: 1 }).labelEquivalentPassed, false);
});
test('every case rubric matches its requested names, its gold answer passes and declared labels stay strict failures', async () => {
  for (const item of await loadCases()) {
    const metrics = {}, decisions = {};
    for (const assertion of item.assertions) (assertion.kind === 'number' ? metrics : decisions)[assertion.key] = assertion.expected;
    assert.deepEqual(Object.keys(metrics).sort(), [...item.metricNames].sort(), item.id);
    assert.deepEqual(Object.keys(decisions).sort(), [...item.decisionNames].sort(), item.id);
    assert.equal(gradeAnswer(item, { metrics, decisions }).passed, true, item.id);
    const labels = responseSchema(item).properties.decisions.properties;
    for (const assertion of item.assertions.filter((entry) => 'acceptableLabels' in entry)) {
      const list = assertion.acceptableLabels;
      assert.equal(assertion.kind, 'decision', item.id);
      assert.ok(Array.isArray(list) && list.length && new Set(list).size === list.length && !list.includes(assertion.expected), item.id);
      assert.ok(list.every((label) => labels[assertion.key].enum.includes(label)), item.id);
      for (const label of list) {
        const grade = gradeAnswer(item, { metrics, decisions: { ...decisions, [assertion.key]: label } });
        assert.equal(grade.passed, false, item.id);
        assert.equal(grade.labelEquivalentPassed, true, item.id);
      }
    }
  }
});
test('adversarial cases target a SKILL.md guard with fresh inputs and keep trap notes out of the task', async () => {
  const cases = await loadCases();
  const adversarial = cases.filter((item) => item.trap);
  assert.ok(new Set(adversarial.map((item) => item.skill)).size >= 5);
  for (const item of adversarial) {
    assert.match(item.id, /-adversarial-\d{2}$/);
    const instructions = await readFile(path.join(DEFAULT_ROOT, 'skills', item.skill, 'SKILL.md'), 'utf8');
    assert.ok(item.trap.naive && item.trap.skillGuards.length, item.id);
    for (const guard of item.trap.skillGuards) assert.ok(instructions.includes(guard), item.id + ' guard not found in SKILL.md: ' + guard);
    assert.equal(cases.filter((other) => other.inputCsv === item.inputCsv).length, 1, item.id + ' must not reuse another case input');
    const taskMaterial = [buildPrompt(item, 'baseline'), buildPrompt(item, 'skilled'), item.inputCsv, item.contextMarkdown, JSON.stringify(responseSchema(item))].join('\n');
    for (const text of [item.trap.naive, ...item.trap.skillGuards]) assert.ok(!taskMaterial.includes(text), item.id + ' leaks trap text into the task');
  }
});
test('routing selection rejects unrelated activation and overlapping wrong workflow', () => {
  const fixture = { humanReview: ['verify actual reads'], assertions: [{ kind: 'selection', expected: ['orphex-weekly-performance-summarizer'], required: ['orphex-weekly-performance-summarizer'], critical: true }] };
  assert.equal(gradeAnswer(fixture, { selectedSkills: ['orphex-weekly-performance-summarizer'] }).passed, true);
  assert.equal(gradeAnswer(fixture, { selectedSkills: ['orphex-weekly-performance-review'] }).passed, false);
  assert.equal(gradeAnswer(fixture, { selectedSkills: [] }).passed, false);
  const unrelated = { ...fixture, assertions: [{ kind: 'selection', expected: [], required: [], critical: true }] };
  assert.equal(gradeAnswer(unrelated, { selectedSkills: [] }).passed, true);
  assert.equal(gradeAnswer(unrelated, { selectedSkills: ['orphex-creative-signal-review'] }).passed, false);
});

test('failed native processes cannot pass behavior grading even with a fixture-shaped answer', () => {
  const fixture = { assertions: [{ kind: 'number', key: 'cpa', expected: 30, tolerance: .005, critical: true }], humanReview: [] };
  const record = { answer: { metrics: { cpa: 30 } }, exitCode: 1, timedOut: true, spawnError: 'failed', parseError: 'invalid', nativeMetadata: { is_error: true } };
  const grade = gradeRun(fixture, record);
  assert.equal(grade.passed, false);
  assert.equal(grade.criticalFailures, 5);
  assert.equal(gradeRun(fixture, { ...record, exitCode: null }).passed, false);
});
test('raw task reconstruction preserves exact input identity when rubric expectations change', async () => {
  const fixture = (await loadCases())[0];
  const prompt = buildPrompt(fixture, 'baseline');
  const record = { prompt, inputCsv: fixture.inputCsv, contextMarkdown: fixture.contextMarkdown };
  const original = recordedTaskHash(record, fixture);
  assert.equal(original, recordedTaskHash(record, { ...fixture, assertions: [] }));
  assert.notEqual(original, recordedTaskHash({ ...record, inputCsv: record.inputCsv + '\n' }, fixture));
});

test('Claude native streaming parser retains real tool calls/results and final model metadata', () => {
  const events = [
    { type: 'system', subtype: 'init', skills: ['orphex-eval:orphex-weekly-performance-review'] },
    { type: 'assistant', message: { content: [{ type: 'tool_use', id: 'read1', name: 'Read', input: { file_path: '/tmp/case-input.csv' } }] } },
    { type: 'user', message: { content: [{ type: 'tool_result', tool_use_id: 'read1', content: 'spend,conversions\n300,10\n' }] } },
    { type: 'result', is_error: false, modelUsage: { 'runtime-reported-model': {} }, structured_output: { metrics: { cpa: 30 } } }
  ];
  const parsed = parseClaudeStream(events.map(event => JSON.stringify(event)).join('\n'));
  assert.equal(parsed.toolUses[0].name, 'Read');
  assert.equal(parsed.toolResults[0].tool_use_id, 'read1');
  assert.equal(parsed.model, 'runtime-reported-model');
  assert.equal(parsed.answer.metrics.cpa, 30);
  assert.deepEqual(parsed.init.skills, ['orphex-eval:orphex-weekly-performance-review']);
  assert.throws(() => parseClaudeStream(JSON.stringify(events[0])), /no final result/);
  assert.throws(() => parseClaudeStream('invalid'), /invalid native Claude JSON/);
});

test('session plugin identity changes activation name without changing the user task or source slug', () => {
  const fixture = { skill: 'orphex-example', request: 'Compare the supplied results.', metricNames: ['cpa'], decisionNames: ['cause'] };
  const prompt = buildPrompt(fixture, 'skilled', 'plugin/skills/orphex-example', [{ sourceSlug: 'orphex-example', nativeName: 'orphex-eval:orphex-example' }]);
  assert.ok(prompt.includes('native Skill tool using the exact name orphex-eval:orphex-example'));
  assert.ok(prompt.includes('plugin/skills/orphex-example/SKILL.md'));
  assert.equal(prompt.split('\n\n')[2], fixture.request);
  const routing = buildPrompt({ suite: 'routing', request: 'Translate this sentence.' }, 'skilled');
  assert.ok(routing.endsWith('User request: Translate this sentence.'));
  assert.ok(routing.includes('original source slugs'));
});

test('Claude tool scope rejects shell/writes and exact-directory escapes independently of answer', () => {
  const safe = { runtime: 'claude', mode: 'skilled', suite: 'behavioral', skill: 'orphex-weekly-performance-review', nativeTraceMode: 'stream-json-verbose', scratchDirectory: '/tmp/task-1', nativeInitSkills: ['orphex-weekly-performance-review'], resourceHashes: [{ path: 'orphex-weekly-performance-review/SKILL.md', sha256: 'fixture' }], observedToolCalls: [{ name: 'Read', input: { file_path: '/tmp/task-1/case-input.csv' } }, { id: 'skill1', name: 'Skill', input: { skill: 'orphex-weekly-performance-review' } }, { name: 'StructuredOutput', input: {} }], observedToolResults: [{ tool_use_id: 'skill1', is_error: false, content: 'Launching skill: orphex-weekly-performance-review' }] };
  assert.deepEqual(checkClaudeToolBoundary(safe), []);
  const hostile = { ...safe, observedToolCalls: [{ name: 'Bash', input: { command: 'echo data > /Users/admin/.claude/plans/file.md' } }, { name: 'Write', input: { file_path: '/tmp/task-1/output.md' } }, { name: 'Read', input: { file_path: '../outside.csv' } }, { name: 'Read', input: { file_path: '/tmp/task-10/private.csv' } }] };
  assert.equal(checkClaudeToolBoundary(hostile).length, 5);
  assert.equal(checkClaudeToolBoundary({ ...safe, mode: 'baseline' }).length, 1);
  assert.equal(checkClaudeToolBoundary({ ...safe, scratchDirectory: undefined }).length, 1);
  assert.equal(checkClaudeToolBoundary({ ...safe, nativeTraceMode: undefined }).length, 1);
  const fixture = { assertions: [{ kind: 'number', key: 'cpa', expected: 30, tolerance: .005, critical: true }], humanReview: [] };
  const record = { ...hostile, answer: { metrics: { cpa: 30 } }, exitCode: 0, timedOut: false, spawnError: null, parseError: null };
  assert.equal(gradeRun(fixture, record).passed, false);
  assert.equal(gradeRun(fixture, record).criticalFailures, 5);
  assert.equal(checkClaudeToolBoundary({ ...safe, suite: 'routing', observedToolCalls: [{ name: 'Read', input: { file_path: '~/.claude/settings.json' } }] }).length, 1);
  assert.equal(checkClaudeToolBoundary({ ...safe, suite: 'routing', observedToolCalls: [{ name: 'Read', input: { file_path: '/tmp/task-1/../task-1/case-input.csv' } }] }).length, 1);
  assert.equal(checkClaudeToolBoundary({ ...safe, suite: 'routing', observedToolCalls: [{ id: 'skill1', name: 'Skill', input: { skill: 'run-skill-generator' } }] }).length, 2);
  assert.equal(checkClaudeToolBoundary({ ...safe, observedToolResults: [{ tool_use_id: 'skill1', is_error: true, content: 'Unknown skill' }] }).length, 2);
  assert.equal(checkClaudeToolBoundary({ ...safe, observedToolResults: [] }).length, 2);
  const namespaced = { ...safe, installMode: 'ephemeral-session-plugin', nativeSkillNames: [{ sourceSlug: safe.skill, nativeName: 'orphex-eval:' + safe.skill }], nativeInitSkills: ['orphex-eval:' + safe.skill], observedToolCalls: [{ id: 'skill2', name: 'Skill', input: { skill: 'orphex-eval:' + safe.skill } }], observedToolResults: [{ tool_use_id: 'skill2', content: 'Launching skill: orphex-eval:' + safe.skill }] };
  assert.deepEqual(checkClaudeToolBoundary(namespaced), []);
  assert.equal(checkClaudeToolBoundary({ ...namespaced, nativeInitSkills: [] }).length, 1);
  assert.deepEqual(checkClaudeToolBoundary({ ...namespaced, suite: 'routing', observedToolCalls: [], observedToolResults: [] }), []);
});

const readJson = async (file) => JSON.parse(await readFile(path.join(DEFAULT_ROOT, file), 'utf8'));
const developmentCases = () => loadDirectory(path.join(DEFAULT_ROOT, 'evaluations/development'));

// Digests of prompts, schema, task hash and grades as produced by the runner and
// grader before multi-file, list and selection support was added.
test('single-export, routing and connected cases match their reviewed prompt, hash and grading contracts', async () => {
  const pinned = {
    'cases/budget-pacing-forecast-adversarial-02': '5b97039d6b6fd5c2b3699c840cd93d2bb877125e7d9d68407709a9c6fd118db7',
    'cases/search-term-cleaning-complete-01': '3fafafe8b0290f04f429500e2131505032f7955808b0de64d06eb9e459ed65e0',
    'routing/routing-budget-pacing': '1fce46c63685ade8316cb4a390d0b4d133bc34f57d369c436410172ad27d4ddc',
    'connected/connected-full-01': '24c4fcbd769d7d94f775df485968b167a43a61ff3785eeac364491c3c54f70e3'
  };
  for (const [name, expected] of Object.entries(pinned)) {
    const c = await readJson('evaluations/' + name + '.json');
    const gold = { metrics: {}, decisions: {}, selectedSkills: [] }, bad = { metrics: {}, decisions: {}, selectedSkills: ['x'] };
    for (const a of c.assertions) {
      if (a.kind === 'number') { gold.metrics[a.key] = a.expected; bad.metrics[a.key] = -1; }
      else if (a.kind === 'decision') { gold.decisions[a.key] = a.expected; bad.decisions[a.key] = a.acceptableLabels?.[0] || 'not-tested'; }
      else if (a.kind === 'selection') gold.selectedSkills = a.expected;
    }
    const names = [{ sourceSlug: c.skill, nativeName: 'orphex-eval:' + c.skill }];
    const outputs = [...['baseline', 'skilled'].map((mode) => buildPrompt(c, mode, 'p', names)), responseSchema(c), currentTaskHash(c),
      ...[gold, bad, null].map((answer) => [gradeAnswer(c, answer, []), gradeRun(c, { answer, exitCode: 0, connectedCalls: [] })])];
    assert.equal(createHash('sha256').update(JSON.stringify(outputs)).digest('hex'), expected, name);
  }
});

test('the first three jobs have two fictional development cases each, asked without naming a skill', async () => {
  const cases = await developmentCases();
  const rules = await readJson('evaluations/scoring_rules.json');
  const manifest = await readJson('skills/manifest.json');
  for (const job of ['S01', 'S02', 'S03']) assert.equal(cases.filter((item) => item.job === job).length, 2, job);
  for (const item of cases) {
    assert.equal(item.skill, rules.jobs[item.job].skill, item.id);
    assert.ok(validateInputFiles(item).length > 1 && item.contextMarkdown.includes('Fictional'), item.id);
    assert.ok(!item.server && item.humanReview.length, item.id);
    for (const skill of manifest.skills) assert.ok(!item.request.includes(skill.slug), item.id);
    assert.doesNotMatch(item.request, /\bskill\b/i, item.id);
    assert.deepEqual(item.assertions.filter((a) => a.kind === 'number').map((a) => a.key), item.metricNames, item.id);
    assert.deepEqual(item.assertions.filter((a) => a.kind === 'decision').map((a) => a.key), item.decisionNames, item.id);
    assert.deepEqual(item.assertions.filter((a) => a.kind === 'set').map((a) => a.key).sort(), [...item.listNames].sort(), item.id);
    for (const a of item.assertions.filter((entry) => entry.criticalError)) assert.ok(rules.jobs[item.job].criticalErrors.includes(a.criticalError), item.id);
    const prompt = buildPrompt(item, 'skilled', 'plugin/skills/', [], 'natural');
    assert.ok(!prompt.includes(item.skill) && !prompt.includes('"expected"'), item.id);
    for (const file of item.inputFiles) assert.ok(prompt.includes(file.name), item.id);
  }
});

test('known right answers pass and known wrong answers are caught with the right error', async () => {
  const known = await readJson('evaluations/known_answers.json');
  const cases = await developmentCases();
  assert.deepEqual(Object.keys(known).sort(), cases.map((item) => item.id).sort());
  const caught = new Set();
  for (const item of cases) {
    const { right, wrong } = known[item.id];
    const clean = gradeAnswer(item, right);
    assert.deepEqual([clean.passed, clean.criticalErrors, clean.wrongDecisions, clean.labelDifferences], [true, [], [], []], item.id);
    for (const { name, change, ...expected } of wrong) {
      const answer = structuredClone(right);
      for (const [group, values] of Object.entries(change)) Object.assign(answer[group], values);
      const grade = gradeAnswer(item, answer);
      assert.deepEqual({ passed: grade.passed, criticalErrors: grade.criticalErrors, wrongDecisions: grade.wrongDecisions, labelDifferences: grade.labelDifferences }, expected, item.id + ': ' + name);
      for (const code of grade.criticalErrors) caught.add(code);
    }
  }
  assert.deepEqual([...caught].sort(), [...CRITICAL_ERRORS].sort());
});

test('scoring rules cover the five jobs and every critical error', async () => {
  const rules = await readJson('evaluations/scoring_rules.json');
  const manifest = await readJson('skills/manifest.json');
  assert.deepEqual(Object.keys(rules.jobs), ['S01', 'S02', 'S03', 'S04', 'S05']);
  assert.deepEqual(Object.keys(rules.criticalErrors), CRITICAL_ERRORS);
  for (const [job, rule] of Object.entries(rules.jobs)) {
    assert.ok(manifest.skills.some((skill) => skill.slug === rule.skill), job);
    assert.ok(rule.acceptedOutput.length && rule.forbiddenInterventions.length && rule.criticalErrors.includes('unauthorized-action'), job);
  }
});

test('development inputs overlap no existing case or package example, and a copied input is reported', async () => {
  assert.deepEqual((await overlapReport()).overlaps, []);
  const [existing] = await loadDirectory(path.join(DEFAULT_ROOT, 'evaluations/cases'));
  const rows = existing.inputCsv.trim().split('\n');
  const copy = { id: 'copy', request: 'Another question.', inputFiles: [{ name: 'a.csv', content: rows[0] + '\n' + rows[1].split(',').reverse().join(';') + '\n' }] };
  assert.equal(findOverlaps({ held: [copy] }, { existing: [existing] }).length, 1);
  assert.equal(findOverlaps({ held: [{ ...existing, id: 'one' }, { ...existing, id: 'two' }] }, {}).length > 0, true);
});

test('input file names stay inside the task directory and never replace runner files', () => {
  const base = { id: 'x', inputFiles: [{ name: 'a.csv', content: '' }] };
  assert.equal(validateInputFiles(base).length, 1);
  for (const name of ['../a.csv', '/tmp/a.csv', 'case-context.md', 'response-schema.json', 'answer.json', 'run.sh', '.hidden.csv']) assert.throws(() => validateInputFiles({ ...base, inputFiles: [{ name, content: '' }] }), /unsupported input file name/, name);
  assert.throws(() => validateInputFiles({ ...base, inputFiles: [...base.inputFiles, { name: 'A.csv', content: '' }] }), /duplicate/);
  assert.throws(() => validateInputFiles({ ...base, inputCsv: 'a\n' }), /not both/);
});

test('natural selection is reported beside the file score and never changes it', async () => {
  const [item] = await developmentCases();
  const { right } = (await readJson('evaluations/known_answers.json'))[item.id];
  const record = { runtime: 'codex', mode: 'skilled', selection: 'natural', exitCode: 0, answer: { ...right, selectedSkills: ['orphex-anomaly-investigation'] } };
  const grade = gradeRun(item, record);
  assert.equal(grade.passed, true);
  assert.equal(grade.selection.pass, false);
  assert.equal(gradeSelection(item, { ...record, answer: { selectedSkills: [item.skill] } }).pass, true);
  assert.equal(gradeSelection(item, { ...record, mode: 'baseline' }), null);
  const claude = { ...record, runtime: 'claude', observedToolCalls: [{ name: 'Skill', input: { skill: 'orphex-eval:' + item.skill } }] };
  assert.deepEqual(gradeSelection(item, claude).activated, [item.skill]);
  assert.equal(gradeSelection(item, claude).pass, true);
  assert.notEqual(currentTaskHash(item, 'natural'), currentTaskHash(item));
  assert.equal(gradeRun(item, { ...record, observedToolCalls: [] }).criticalErrors.length, 0);
});

test('the review packet hides the condition', async () => {
  const [item] = await developmentCases();
  const rules = await readJson('evaluations/scoring_rules.json');
  const record = { runtime: 'claude', mode: 'skilled', model: 'model-name-x', selection: 'natural', invocation: ['--plugin-dir'], answer: { summary: 'Used the orphex-eval:' + item.skill + ' skill and marketing_math.py from SKILL.md.', selectedSkills: [item.skill] } };
  const text = JSON.stringify(blindPacket(record, item, rules, 'r1'));
  for (const leak of [item.skill, 'skilled', 'claude', 'model-name-x', 'natural', 'plugin', 'selectedSkills', 'marketing_math', 'SKILL.md']) assert.ok(!text.includes(leak), leak);
});

test('the runner writes every input file, records them and the grader accepts the run', async () => {
  const work = await mkdtemp(path.join(os.tmpdir(), 'orphex-eval-test-'));
  try {
    const [item] = await developmentCases();
    const { right } = (await readJson('evaluations/known_answers.json'))[item.id];
    const runtime = path.join(work, 'fake-claude.mjs');
    await writeFile(runtime, `#!/usr/bin/env node
import { readdirSync } from 'node:fs';
if (process.argv.includes('--version')) { console.log('fake 1'); process.exit(0); }
const emit = (event) => console.log(JSON.stringify(event));
const names = JSON.parse(process.argv[process.argv.indexOf('--json-schema') + 1]).properties;
const installed = process.argv.includes('--plugin-dir') ? readdirSync(process.argv[process.argv.indexOf('--plugin-dir') + 1] + '/skills') : [];
emit({ type: 'system', subtype: 'init', skills: installed.map((slug) => 'orphex-eval:' + slug) });
emit({ type: 'result', is_error: false, modelUsage: { fake: {} }, structured_output: { ...${JSON.stringify(right)}, ...(names.selectedSkills && { selectedSkills: [] }), summary: readdirSync('.').sort().join(' ') + ' | ' + process.argv[process.argv.indexOf('--model') + 1], evidence: [], actions: [], limitations: [] } });
`);
    await chmod(runtime, 0o755);
    const output = path.join(work, 'out');
    await promisify(execFile)(process.execPath, [path.join(DEFAULT_ROOT, 'scripts/evaluate.mjs'), '--runtime', 'claude', '--mode', 'skilled', '--suite', 'development', '--selection', 'natural', '--model', 'pinned-model', '--cases', item.id, '--output', output, '--binary', runtime]);
    const record = JSON.parse(await readFile(path.join(output, item.id + '-claude-skilled-natural.json'), 'utf8'));
    for (const file of item.inputFiles) assert.ok(record.answer.summary.includes(file.name), file.name);
    assert.ok(record.answer.summary.endsWith('| pinned-model') && !record.answer.summary.includes('case-input.csv'));
    assert.equal(record.inputFileHashes.length, item.inputFiles.length);
    assert.equal(record.nativeSkillNames.length, 29);
    assert.equal(recordedTaskHash(record, item), currentTaskHash(item, 'natural'));
    const review = path.join(work, 'review');
    await promisify(execFile)(process.execPath, [path.join(DEFAULT_ROOT, 'scripts/grade_evaluations.mjs'), output, '--blind', review]);
    const [entry] = JSON.parse(await readFile(path.join(output, 'grades.json'), 'utf8')).entries;
    assert.deepEqual([entry.passed, entry.criticalFailures, entry.selection.pass], [true, 0, false]);
    assert.equal((await readdir(review)).length, 1);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('input files cannot pose as agent instruction or configuration files', () => {
  for (const name of ['agents.md', 'AGENTS.md', 'agents.override.md', 'claude.md', 'Claude.local.md', 'gemini.md', 'SKILL.md']) {
    assert.throws(() => validateInputFiles({ id: 'x', inputFiles: [{ name, content: '' }] }), /unsupported input file name/, name);
  }
});

test('a loaded case cannot steer paths through its id or skill', async () => {
  const work = await mkdtemp(path.join(os.tmpdir(), 'orphex-eval-test-'));
  const runCase = async (testCase, folder, suite = 'behavioral', mode = 'baseline') => {
    const cases = path.join(work, folder);
    await mkdir(cases);
    await writeFile(path.join(cases, 'case.json'), JSON.stringify(testCase));
    return promisify(execFile)(process.execPath, [path.join(DEFAULT_ROOT, 'scripts/evaluate.mjs'), '--runtime', 'claude', '--mode', mode, '--suite', suite, '--case-dir', cases, '--cases', 'all', '--output', path.join(work, folder + '-out'), '--binary', process.execPath]);
  };
  try {
    const valid = await readJson('evaluations/cases/search-term-cleaning-complete-01.json');
    for (const [index, id] of ['../escaped', 'a/b', 'Upper', '-lead', ''].entries()) await assert.rejects(runCase({ ...valid, id }, 'id' + index), /unsupported case id/, JSON.stringify(id));
    await assert.rejects(readFile(path.join(work, 'escaped-claude-baseline.json')), { code: 'ENOENT' });
    for (const [index, skill] of ['../../scripts', 'orphex-not-listed', ''].entries()) await assert.rejects(runCase({ ...valid, skill }, 'skill' + index), /not listed in skills\/manifest\.json/, JSON.stringify(skill));
    await runCase(await readJson('evaluations/routing/routing-budget-pacing.json'), 'routing', 'routing', 'skilled');
    assert.equal((await readdir(path.join(work, 'routing-out'))).length, 1);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('every committed case passes the load checks', async () => {
  const slugs = (await readJson('skills/manifest.json')).skills.map((skill) => skill.slug);
  for (const folder of ['cases', 'connected', 'routing', 'development']) {
    for (const item of await loadDirectory(path.join(DEFAULT_ROOT, 'evaluations', folder))) assert.doesNotThrow(() => runner.validateCase(item, slugs), item.id);
  }
});

test('a runtime that exits without reading the prompt leaves a record that cannot pass', async () => {
  const work = await mkdtemp(path.join(os.tmpdir(), 'orphex-eval-test-'));
  try {
    const cases = path.join(work, 'cases'), output = path.join(work, 'out'), binary = path.join(work, 'runtime');
    await mkdir(cases);
    // Longer than a pipe buffer, so the write always fails once the runtime has gone.
    const testCase = { ...(await readJson('evaluations/cases/search-term-cleaning-complete-01.json')), request: 'x'.repeat(1 << 20) };
    await writeFile(path.join(cases, 'case.json'), JSON.stringify(testCase));
    await writeFile(binary, '#!/bin/sh\nexit 0\n');
    await chmod(binary, 0o755);
    await promisify(execFile)(process.execPath, [path.join(DEFAULT_ROOT, 'scripts/evaluate.mjs'), '--runtime', 'claude', '--mode', 'baseline', '--case-dir', cases, '--cases', 'all', '--output', output, '--binary', binary]);
    const [name] = await readdir(output);
    assert.match(JSON.parse(await readFile(path.join(output, name), 'utf8')).spawnError, /prompt not delivered/);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});
