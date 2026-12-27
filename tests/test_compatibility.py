"""Keep the documented SDK floor in the installer's compatibility check."""
import re
import unittest
from pathlib import Path


class Compatibility(unittest.TestCase):
    def test_minimum_host_matches_installation_guide(self):
        root = Path(__file__).resolve().parents[1]
        manifest = (root / 'plugin.yaml').read_text(encoding='utf-8')
        floor = re.search(r'''(?m)^requires_hermes:\s*['"]>=(\d+\.\d+\.\d+)['"]$''', manifest)
        self.assertIsNotNone(floor, 'declare the first verified Hermes SDK version')
        guide = (root / 'README.md').read_text(encoding='utf-8')
        self.assertIn(f'Hermes {floor[1]} or later', guide)
