import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { parseCsv } from '../scripts/catalog.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (name) => readFile(path.join(root, name), 'utf8');
const COLUMNS = ['status', 'stable_id', 'source', 'period', 'decision', 'basis', 'uncertainty', 'owner', 'check_date'];
const HEADING = '## Keep the decision and reuse it\n';

function records(rows) {
  const [header, ...body] = rows;
  return body.map((row) => Object.fromEntries(header.map((name, index) => [name, row[index]])));
}

test('every skill carries the same decision record instructions', async () => {
  const manifest = JSON.parse(await read('skills/manifest.json'));
  const sections = new Set();
  for (const { slug } of manifest.skills) {
    const content = await read('skills/' + slug + '/SKILL.md');
    assert.equal(content.split(HEADING).length, 2, slug);
    sections.add(content.split(HEADING)[1].split('\n## ')[0].trim());
  }
  assert.equal(sections.size, 1);
  const [section] = sections;
  for (const column of COLUMNS) assert.ok(section.includes('`' + column + '`'), column);
});

test('worked example derives all four states from its saved record and input rows', async () => {
  const skill = 'skills/orphex-merchant-feed-health-check/';
  const blocks = [...(await read(skill + 'references/example-output.md')).matchAll(/```csv\n([\s\S]*?)```/g)].map((match) => parseCsv(match[1]));
  assert.equal(blocks.length, 2);
  for (const rows of blocks) {
    assert.deepEqual(rows[0], COLUMNS);
    for (const cell of rows.flat()) assert.doesNotMatch(cell, /^[=+\-@\t\r]/);
  }
  const [earlier, current] = blocks.map(records);
  assert.ok(current.some((row) => row.basis.startsWith("'-")), 'shows a protected formula-like cell');

  const input = records(parseCsv(await read(skill + 'assets/example-input.csv')));
  const rowFor = (id) => input.find((row) => id.startsWith(row.item_id + ' / ' + row.destination + ' / '));
  const earlierIds = new Set(earlier.map((row) => row.stable_id));
  const currentById = new Map(current.map((row) => [row.stable_id, row]));
  for (const id of earlierIds) assert.ok(currentById.has(id), 'earlier open id is kept: ' + id);
  assert.deepEqual(current.map((row) => row.status).sort(), ['continuing', 'data missing', 'new', 'resolved']);
  for (const row of current) {
    const match = rowFor(row.stable_id);
    assert.equal(earlierIds.has(row.stable_id), row.status !== 'new', row.stable_id);
    assert.equal(Boolean(match), row.status !== 'data missing', row.stable_id);
    if (row.status === 'resolved') {
      assert.equal(match.status, 'eligible');
      assert.equal(match.issue_code, 'none');
      assert.equal(match.feed_price, match.landing_price);
    }
  }
});
