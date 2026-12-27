import json
from pathlib import Path
import subprocess
import sys
import unittest


class MultilingualBaseline(unittest.TestCase):
    def test_reopened_store_report(self):
        runner = Path(__file__).with_name('multilingual.py')
        result = subprocess.run([sys.executable, str(runner)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        report = json.loads(result.stdout)
        self.assertEqual(set(report), {'en', 'hi', 'hi-Latn', 'es', 'fr', 'de', 'pt-BR', 'ar', 'zh', 'ja'})
        for variant, data in report.items():
            with self.subTest(variant=variant):
                self.assertEqual(data['violations'], [])
                for group in ('exact', 'same', 'cross', 'unrelated'):
                    scores = data[group]
                    self.assertGreaterEqual(scores['n'], 2)
                    self.assertLessEqual(scores['top1'], scores['top3'])
                    self.assertLessEqual(scores['top3'], scores['n'])
                    self.assertEqual(scores['n'], scores['clean'] + len(scores['misses']))
                self.assertGreater(data['exact']['top1'], 0)
                for mode in ('auto', 'tool', 'mirror'):
                    self.assertGreaterEqual(data[mode]['eligible'], 2)
                    self.assertGreaterEqual(data[mode]['denied'], 1)
                    self.assertEqual(data[mode]['wrong_saves'], 0)
                self.assertEqual(data['tool']['correct'], data['tool']['eligible'])
