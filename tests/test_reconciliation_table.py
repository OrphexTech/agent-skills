import csv
import json
import re
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / 'skills/orphex-measurement-consistency-check'
PARTS = ['Explained', 'Remaining', 'Not comparable']


def read(name):
    return (FOLDER / name).read_text(encoding='utf-8')


def reconciliation(text):
    """The rows of the one table that carries all three parts."""
    tables = [[[cell.strip() for cell in line.strip('|').split('|')] for line in block.splitlines()] for block in re.findall(r'(?:^\|.*\|\n)+', text, re.M)]
    [(header, _, *rows)] = [table for table in tables if set(PARTS) <= set(table[0])]
    return [dict(zip(header, row, strict=True)) for row in rows]


def signed(cell):
    """The amounts of a cell without its explanation; an empty cell adds nothing."""
    return [int(number.replace('−', '-')) for number in re.findall(r'(?<![\w−-])[+−]?\d+', re.sub(r'\(.*?\)|:.*', '', cell))]


class ReconciliationTableTests(unittest.TestCase):
    def difference(self, row):
        """Observed difference, once its subtraction and the sum of the three parts are checked."""
        first, second, result = signed(re.sub(r' − (?=\d)', ' ', row['Observed difference'].replace('=', ' ')))
        self.assertEqual(first - second, result, row)
        self.assertEqual(sum(sum(signed(row[part])) for part in PARTS), result, row)
        return first, second, result

    def test_the_example_places_every_difference_once(self):
        counts = [(row['source'], int(row['count'])) for row in csv.DictReader(read('assets/example-input.csv').splitlines())]
        rows = reconciliation(read('references/example-output.md'))
        # One line per neighbouring pair in source order: the outer pair would count the same amounts again.
        self.assertEqual([row['Pair'] for row in rows], [first + ' − ' + second for (first, _), (second, _) in zip(counts, counts[1:])])
        self.assertEqual([self.difference(row) for row in rows], [(first, second, first - second) for (_, first), (_, second) in zip(counts, counts[1:])])
        self.assertTrue(all(sum(bool(row[part]) for part in PARTS) == 1 and not row['Explained'] for row in rows), 'the input holds no record that explains a difference')
        self.assertEqual([part for row in rows for part in PARTS if row[part]], ['Not comparable', 'Remaining'])

    def test_the_contract_table_follows_from_its_printed_request(self):
        text = read('references/input-contract.md')
        [block] = re.findall(r'~~~json\n(.*?)~~~', text, re.S)
        shop, crm = ({row['order_id']: row for row in file['rows']} for file in json.loads(block)['files'])
        days = sorted({row['date'] for row in shop.values()})
        rows = reconciliation(text)
        self.assertEqual([row['Period'] for row in rows], [*days, 'Both days'])
        for row, period in zip(rows, [[day] for day in days] + [days]):
            first = {item: line['revenue'] for item, line in shop.items() if line['date'] in period}
            second = {item: line['revenue'] for item, line in crm.items() if line['date'] in period and line['status'] == 'accepted'}
            self.assertEqual(self.difference(row)[:2], (sum(first.values()), sum(second.values())))
            both = shop.keys() & crm.keys()
            self.assertEqual(sum(signed(row['Explained'])), sum(first.get(item, 0) - second.get(item, 0) for item in both))
            only = [sum(value for item, value in first.items() if item not in both), -sum(value for item, value in second.items() if item not in both)]
            self.assertEqual(signed(row['Remaining']), [amount for amount in only if amount])
            self.assertEqual(row['Not comparable'], '')

    def test_the_instructions_name_the_columns_of_the_example(self):
        section = read('SKILL.md').split('## Recommended output\n')[1].split('\n## ')[0].lower()
        for column in reconciliation(read('references/example-output.md'))[0]:
            self.assertIn(column.lower(), section)


if __name__ == '__main__':
    unittest.main()
