// Proves that development inputs, and any case directory given on the command
// line, share no input with each other, the existing cases or the package
// examples: node evaluations/check_overlap.mjs [CASE_DIRECTORY ...]
import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const squash = (value) => String(value).toLowerCase().replace(/\s+/g, ' ').trim();
// A data row is compared as its set of values, so reordered columns, another
// delimiter or 90 against 90.00 still match.
function dataRows(content) {
  return content.split(/\r?\n/).slice(1).map((line) => line.split(/[,;\t|]/).map((cell) => squash(cell.replace(/"/g, ''))).filter(Boolean)
    .map((cell) => /^-?\d+(\.\d+)?$/.test(cell) ? String(Number(cell)) : cell).sort()).filter((cells) => cells.length >= 3).map((cells) => cells.join('|'));
}
export function fingerprints(testCase) {
  const contents = testCase.inputFiles ? testCase.inputFiles.map((file) => file.content) : [testCase.inputCsv].filter(Boolean);
  const keys = contents.flatMap((content) => ['file:' + squash(content), ...dataRows(content).map((row) => 'row:' + row)]);
  if (testCase.request) keys.push('task:' + squash(testCase.request + ' ' + (testCase.contextMarkdown || '')));
  return [...new Set(keys)];
}
export async function loadDirectory(directory) {
  const names = (await readdir(directory)).filter((name) => name.endsWith('.json')).sort();
  return Promise.all(names.map(async (name) => JSON.parse(await readFile(path.join(directory, name), 'utf8'))));
}
export async function packageExamples() {
  const manifest = JSON.parse(await readFile(path.join(ROOT, 'skills/manifest.json'), 'utf8'));
  return Promise.all(manifest.skills.map(async (skill) => ({ id: skill.slug, inputCsv: await readFile(path.join(ROOT, 'skills', skill.slug, 'assets/example-input.csv'), 'utf8') })));
}
// `fresh` sets must be new against everything; `known` sets are only compared
// with fresh ones, because connected cases deliberately reuse their base case.
export function findOverlaps(fresh, known) {
  const seen = new Map(), overlaps = [];
  for (const [set, cases] of Object.entries(known)) for (const item of cases) for (const key of fingerprints(item)) seen.set(key, set + '/' + item.id);
  for (const [set, cases] of Object.entries(fresh)) for (const item of cases) {
    const owner = set + '/' + item.id;
    for (const key of fingerprints(item)) {
      if (seen.has(key) && seen.get(key) !== owner) overlaps.push({ first: seen.get(key), second: owner, shared: key.slice(0, 120) });
      else seen.set(key, owner);
    }
  }
  return overlaps;
}
export async function overlapReport(extraDirectories = []) {
  const known = { existing: [] };
  for (const folder of ['cases', 'connected', 'routing']) known.existing.push(...await loadDirectory(path.join(ROOT, 'evaluations', folder)));
  known.examples = await packageExamples();
  const fresh = { development: await loadDirectory(path.join(ROOT, 'evaluations/development')) };
  for (const directory of extraDirectories) fresh[path.resolve(directory)] = await loadDirectory(directory);
  const counts = Object.fromEntries(Object.entries({ ...known, ...fresh }).map(([set, cases]) => [set, cases.length]));
  return { counts, overlaps: findOverlaps(fresh, known) };
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { counts, overlaps } = await overlapReport(process.argv.slice(2));
  console.log(JSON.stringify(counts));
  for (const overlap of overlaps) console.error('OVERLAP: ' + overlap.first + ' and ' + overlap.second + ': ' + overlap.shared);
  console.log(overlaps.length ? overlaps.length + ' overlaps' : 'no overlapping inputs');
  if (overlaps.length) process.exitCode = 1;
}
