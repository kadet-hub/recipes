"""RCP-592: a job matrix has one dimension, so its size does not multiply up to GitHub's limit of 256 jobs."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

import check

WORKFLOWS = Path(__file__).parents[2] / ".github/workflows"


class Workflows(unittest.TestCase):
    def test_every_job_has_a_time_limit(self):
        """RCP-611: without one a hanging job holds its runner for six hours."""
        unlimited = [f"{f.name} {name}" for f in WORKFLOWS.glob("*.yml")
                     for name, job in yaml.safe_load(f.read_text())["jobs"].items()
                     if "runs-on" in job and "timeout-minutes" not in job]
        self.assertEqual(unlimited, [])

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

    def test_only_tag_reads_the_app_key(self):
        """RCP-605: the job with the App's key runs in the environment release and checks nothing out."""
        jobs = {f"{f.name} {name}": job for f in WORKFLOWS.glob("*.yml")
                for name, job in yaml.safe_load(f.read_text())["jobs"].items()}
        tag = jobs.pop("release.yml tag")
        self.assertEqual(tag["environment"], "release")
        self.assertEqual([s["uses"].partition("@")[0] for s in tag["steps"] if "uses" in s], ["actions/create-github-app-token"])
        self.assertEqual([name for name, job in jobs.items() if "secrets.APP_" in json.dumps(job) or job.get("environment") == "release"], [])


class Published(unittest.TestCase):
    """RCP-597: the step `compare` of published.yml, run on a repository and an index of its own."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        for name in ("app", "db"):
            self.write(f"{name}/init.yml", "v1")
            self.write(f"{name}/tests/smoke", "v1")
        self.sha = self.commit()
        self.index = {"db": {"1.9.0": self.version(), "1.10.0": self.version()},
                      "app": {"1.0.0": self.version(("db", "1.10.0"))}}

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                              cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "c")
        return self.git("rev-parse", "HEAD")

    def version(self, *includes, **more):
        return {"source": {"sha": self.sha}, "includes": [{"name": n, "version": v} for n, v in includes], **more}

    def compare(self):
        steps = yaml.safe_load((WORKFLOWS / "published.yml").read_text())["jobs"]["published"]["steps"]
        with tempfile.TemporaryDirectory() as out:
            (Path(out) / "index.json").write_text(json.dumps({"recipes": self.index}))
            summary = Path(out) / "summary"
            code = subprocess.run(["bash", "-c", next(s["run"] for s in steps if s.get("id") == "compare")], cwd=self.repo,
                                  env={**os.environ, "RUNNER_TEMP": out, "GITHUB_STEP_SUMMARY": str(summary)},
                                  capture_output=True).returncode
            return code, summary.read_text().splitlines()

    def test_published(self):
        self.write("app/tests/smoke", "v2")
        self.commit()
        self.assertEqual(self.compare(), (0, []))

    def test_changed_on_main(self):
        self.write("app/init.yml", "v2")
        self.commit()
        self.assertEqual(self.compare(), (1, ["- app: main has changes that 1.0.0 lacks"]))

    def test_never_published(self):
        self.write("new/init.yml", "v1")
        self.commit()
        self.assertEqual(self.compare(), (1, ["- new: no published version"]))

    def test_outdated_include(self):
        self.index["app"]["1.0.0"] = self.version(("db", "1.9.0"))
        self.assertEqual(self.compare(), (1, ["- app: 1.0.0 includes db 1.9.0, the newest is 1.10.0"]))

    def test_yanked_version_does_not_count(self):
        self.index["db"]["1.10.0"]["yanked"] = "broken"
        self.assertEqual(self.compare(), (1, ["- app: 1.0.0 includes db 1.10.0, the newest is 1.9.0"]))


class Renovate(unittest.TestCase):
    def test_bump_finds_the_version(self):
        """RCP-609: each bumpVersions pattern of renovate.json finds check's VERSION in its file."""
        root = WORKFLOWS.parents[1]
        (rule,) = [r for r in json.loads((root / "renovate.json").read_text())["packageRules"] if "bumpVersions" in r]
        self.assertEqual(rule["matchFileNames"], ["check/**"])
        for bump in rule["bumpVersions"]:
            (path,), (pattern,) = bump["filePatterns"], bump["matchStrings"]
            with self.subTest(path):
                # Renovate's named groups are JavaScript's.
                self.assertEqual(re.findall(pattern.replace("(?<", "(?P<"), (root / path).read_text()), [check.VERSION])


if __name__ == "__main__":
    unittest.main()
