from copy import deepcopy
from pathlib import Path
import unittest

from ensemble_compare import compare, load
from ensemble_report import gather


class EnsembleTests(unittest.TestCase):
    root = Path(__file__).parent / 'data_ensemble'

    def test_baselines(self):
        for group, count in [('dev', 21), ('holdout', 5)]:
            ref = gather(self.root, group)
            data = load(self.root, group)
            self.assertEqual(len(data), count)
            self.assertEqual(ref.keys(), data.keys())
            for key, ratio, signal, *deltas in compare(data, data):
                self.assertEqual(ref[key]['sha256'], data[key]['sha256'])
                self.assertEqual((ratio, signal), (1, 'overlap'))
                self.assertTrue(all(d in (0, 'NA') for d in deltas))

    def test_detect_changes(self):
        before = load(self.root, 'dev')
        after = deepcopy(before)
        after['integer'].update(low_ns='99000', cpu_ns='100000', high_ns='101000')
        after['prompt'].update(low_ns='1', cpu_ns='2', high_ns='3')
        rows = {row[0]: row for row in compare(before, after)}
        self.assertEqual(rows['integer'][2], 'slower')
        self.assertEqual(rows['prompt'][2], 'faster')
        self.assertEqual(rows['json_newlines'][-1], 'NA')
        after['chart']['sha256'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'output mismatch'):
            list(compare(before, after))
        del after['chart']
        with self.assertRaisesRegex(ValueError, 'case set'):
            list(compare(before, after))


if __name__ == '__main__':
    unittest.main()
