"""RCP-592: a job matrix has one dimension, so its size does not multiply up to GitHub's limit of 256 jobs."""

import unittest
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).parents[2] / ".github/workflows"


class Workflows(unittest.TestCase):
    def test_one_dimension_per_matrix(self):
        matrices = {f"{f.name} {name}": list(job["strategy"]["matrix"])
                    for f in WORKFLOWS.glob("*.yml")
                    for name, job in yaml.safe_load(f.read_text())["jobs"].items() if "strategy" in job}
        self.assertIn("ci.yml lint", matrices)
        self.assertEqual({job: keys for job, keys in matrices.items() if len(keys) > 1}, {})

    def test_proofs_wait_for_version(self):
        """RCP-406a: a job runs only when no job it depends on, directly or not, failed or was skipped."""
        jobs = yaml.safe_load((WORKFLOWS / "ci.yml").read_text())["jobs"]

        def ancestors(name):
            needs = jobs[name].get("needs", [])
            needs = {needs} if isinstance(needs, str) else set(needs)
            return needs.union(*map(ancestors, needs))

        for name in ("select", "tools", "lint", "check", "convert"):
            with self.subTest(name):
                self.assertIn("version", ancestors(name))
        self.assertNotIn("if", jobs["version"])
        self.assertNotIn("if", jobs["select"])


if __name__ == "__main__":
    unittest.main()
