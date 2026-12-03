import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import guardar_historico as historico


class FredVintagesTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.dest = base / 'historico'
        self.src = base / 'fred_TEST.csv'
        self.log = self.dest / 'fred_vintages' / self.src.name
        mock = patch.object(historico, 'DEST', self.dest)
        mock.start()
        self.addCleanup(mock.stop)

    def merge(self, timestamp, values):
        with self.src.open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(('date', 'value', 'series', 'retrieved_at_utc'))
            for day, value in values:
                writer.writerow((day, value, 'TEST', timestamp))
        historico.merge_one(self.src)

    def test_revision_and_replay(self):
        day = '2026-11-25'
        t1 = '2026-12-03T11:00:00+00:00'
        t2 = '2026-12-04T12:00:00+01:00'
        self.merge(t1, [(day, '2.30')])
        self.merge(t2, [(day, '2.45')])
        original = self.log.read_bytes()
        self.merge(t2, [(day, '2.450')])
        self.assertEqual(self.log.read_bytes(), original)
        self.assertEqual(historico.fred_as_of(self.log, '2026-12-03T10:59:59Z'), {})
        self.assertEqual(historico.fred_as_of(self.log, t1)[day]['value'], '2.30')
        self.assertEqual(historico.fred_as_of(self.log, t2)[day]['value'], '2.45')
        self.assertEqual(historico.load_rows(self.dest / self.src.name)[1][0]['value'], '2.450')

    def test_old_merge_has_no_vintage_backfill(self):
        self.dest.mkdir()
        (self.dest / self.src.name).write_text('date,value,series\n2026-01-02,5,TEST\n')
        self.merge('2026-12-03T11:00:00Z', [('2026-11-27', '3')])
        self.assertEqual(set(historico.fred_as_of(self.log, '2026-12-03T11:00:00Z')), {'2026-11-27'})
        self.assertEqual(len(historico.load_rows(self.dest / self.src.name)[1]), 2)

    def test_missing_does_not_remove_existing_version(self):
        self.merge('2026-12-03T11:00:00Z', [('2026-11-25', '2.3')])
        self.merge('2026-12-04T11:00:00Z', [('2026-11-26', '2.4')])
        self.assertEqual(len(historico.fred_as_of(self.log, '2026-12-04T12:00:00Z')), 2)

    def test_duplicate_or_naive_input_does_not_mutate_archive(self):
        self.merge('2026-12-03T11:00:00Z', [('2026-11-25', '2.3')])
        prior = self.log.read_bytes()
        for timestamp, values in [
            ('2026-12-03T12:00:00', [('2026-11-25', '2.4')]),
            ('2026-12-03T12:00:00Z', [('2026-11-25', '2.4'), ('2026-11-25', '2.5')]),
            ('2026-12-03T11:00:00Z', [('2026-11-25', '2.4')]),
        ]:
            with self.assertRaises(ValueError):
                self.merge(timestamp, values)
            self.assertEqual(self.log.read_bytes(), prior)

    def test_reject_out_of_order_even_if_latest_fetch_was_unchanged(self):
        day = '2026-11-25'
        self.merge('2026-12-03T11:00:00Z', [(day, '2.3')])
        self.merge('2026-12-05T11:00:00Z', [(day, '2.3')])
        with self.assertRaises(ValueError):
            self.merge('2026-12-04T11:00:00Z', [(day, '2.9')])
        self.assertEqual(historico.fred_as_of(self.log, '2026-12-05T12:00:00Z')[day]['value'], '2.3')

    def test_market_csv_no_vintage_changes(self):
        self.src = self.src.with_name('market_TEST.csv')
        self.src.write_text('date,close\n2026-12-02,10\n')
        historico.merge_one(self.src)
        self.assertFalse(self.log.parent.exists())
        self.assertEqual(historico.load_rows(self.dest / self.src.name)[1][0]['close'], '10')


if __name__ == '__main__':
    unittest.main()
