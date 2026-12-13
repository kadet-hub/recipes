"""RCP-578: an ID of docs/specs/ has one definition."""

import re
import unittest
from collections import Counter
from pathlib import Path

SPECS = Path(__file__).parents[2] / "docs/specs"
DEFINITION = re.compile(r"^(?:- )?((?:RCP|CNV|DEC|AC|OQ)-\d+[a-z]?)(?: \([^)]*\))?:", re.M)


class Specs(unittest.TestCase):
    def test_one_definition_per_id(self):
        found = Counter(i for f in SPECS.rglob("*.md") for i in DEFINITION.findall(f.read_text()))
        self.assertIn("RCP-1", found)
        # #204 and #223 both took RCP-423, and IDs are never renumbered.
        self.assertEqual([i for i, n in found.items() if n > 1], ["RCP-423"])


if __name__ == "__main__":
    unittest.main()
