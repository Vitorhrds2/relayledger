import csv
import tempfile
import unittest
from pathlib import Path
from verify_hosted import BASE, verify


class ExportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.paths = [Path(folder.name)/name for name in ('hosted.csv', 'recovery.csv')]
        self.rows = []
        for path in self.paths:
            with (BASE/path.name).open(newline='', encoding='utf-8-sig') as f:
                self.rows.append(list(csv.reader(f)))

    def run_verify(self):
        for path, rows in zip(self.paths, self.rows):
            with path.open('w', newline='', encoding='utf-8') as f:
                csv.writer(f).writerows(rows)
        return verify(*self.paths)

    def test_order_independent(self):
        for rows in self.rows:
            rows[1:] = reversed(rows[1:])
        result, recovered = self.run_verify()
        self.assertEqual(recovered, 14)
        self.assertEqual(result['ledger'], dict(matches=32, unnecessary=[], missed=[]))
        self.assertEqual(result['last_notice']['matches'], 18)
        self.assertEqual(len(result['last_notice']['unnecessary']), 12)
        self.assertCountEqual(result['last_notice']['missed'], ['both-failed_ABD', 'both-failed_BAD'])

    def test_missing(self):
        self.rows[1].pop()
        self.assertRaises(ValueError, self.run_verify)

    def test_duplicate(self):
        self.rows[0].append(self.rows[0][1])
        self.assertRaises(ValueError, self.run_verify)

    def test_mutated_question(self):
        self.rows[1][2][2] += ' extra'
        self.assertRaises(ValueError, self.run_verify)

    def test_changed_score(self):
        row = self.rows[1][1]
        row[-2] = '0.0' if row[-2]=='1.0' else '1.0'
        self.assertRaises(ValueError, self.run_verify)

    def test_retry_unneeded(self):
        self.rows[1].append(next(r for r in self.rows[0][1:] if r[-2]!='error'))
        self.assertRaises(ValueError, self.run_verify)

    def test_wrong_retry_id(self):
        self.rows[1][1][0] = 'other'
        self.assertRaises(ValueError, self.run_verify)

    def test_unknown_error(self):
        next(r for r in self.rows[0] if r[-2]=='error')[-1] = 'timeout'
        self.assertRaises(ValueError, self.run_verify)

    def test_schema(self):
        self.rows[1][0][-1] = 'other'
        self.assertRaises(ValueError, self.run_verify)
