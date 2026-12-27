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


class Release(unittest.TestCase):
    """RCP-607, RCP-608: release.yml proves what it tags and waits until the registry has published it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        (self.tmp / "bin").mkdir()

    def fake(self, name, script):
        """A command of that name, first on PATH of the step."""
        path = self.tmp / "bin" / name
        path.write_text("#!/bin/bash\n" + script)
        path.chmod(0o755)

    def step(self, workflow, job, **env):
        steps = yaml.safe_load((WORKFLOWS / workflow).read_text())["jobs"][job]["steps"]
        (script,) = [s["run"] for s in steps if s.get("id") in ("select", "wait", "create", "release")]
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "RUNNER_TEMP": str(self.tmp),
               "GITHUB_OUTPUT": str(self.tmp / "output"), **env}
        return subprocess.run(["bash", "-c", script], cwd=self.tmp, env=env, capture_output=True, text=True)

    def release(self, tag, exists):
        """The step release of check-release for that tag; `exists` says whether gh finds a release."""
        self.fake("uv", """while [[ $1 != -o ]]; do shift; done; echo '{"metadata":{"component":{}}}' >"$2"\n""")
        self.fake("gh", f"""echo "$2" >>"{self.tmp}/calls"; [[ $2 != view ]] || exit {0 if exists else 1}\n""")
        (self.tmp / "calls").unlink(missing_ok=True)
        code = self.step("check-release.yml", "sbom", GITHUB_REF_NAME=tag, GITHUB_REPOSITORY="o/r").returncode
        calls = self.tmp / "calls"
        return code, calls.read_text().split() if calls.exists() else []

    def test_check_release_reruns_and_refuses_candidates(self):
        self.assertEqual(self.release("check-v1.2.3", exists=False), (0, ["view", "create"]))
        self.assertEqual(self.release("check-v1.2.3", exists=True), (0, ["view", "upload", "edit"]))
        for tag in ("check-v1.2.3-rc1", "check-v1.2", "check-v1.2.3.4"):
            with self.subTest(tag):
                self.assertEqual(self.release(tag, exists=False), (1, []))

    def test_tag_needs_the_proof_of_its_recipes(self):
        jobs = yaml.safe_load((WORKFLOWS / "release.yml").read_text())["jobs"]
        self.assertTrue(jobs["ci"]["uses"].endswith("/ci.yml"))
        self.assertEqual(jobs["ci"]["with"], {"tags": "${{ needs.plan.outputs.tags }}"})
        self.assertIn("ci", jobs["tag"]["needs"])
        self.assertIn("tag", jobs["published"]["needs"])

    def test_select_keeps_the_recipes_of_the_tags(self):
        selected = [{"name": n, "level": "deploys"} for n in ("app", "app-vault", "db")]
        self.fake("uv", f"echo 'recipes={json.dumps(selected)}'; echo all=1")
        for tags, lines in (("app-vault-v1.2.0 db-v10.0.1", [f"recipes={json.dumps(selected[1:], separators=(',', ':'))}"]),
                            ("", [f"recipes={json.dumps(selected)}", "all=1"])):
            with self.subTest(tags):
                (self.tmp / "output").unlink(missing_ok=True)
                self.assertEqual(self.step("ci.yml", "select", EVENT="push", TAGS=tags).returncode, 0)
                self.assertEqual((self.tmp / "output").read_text().splitlines(), lines)

    def test_tag_without_its_recipe_fails_select(self):
        self.fake("uv", "echo 'recipes=[{\"name\": \"app\", \"level\": \"deploys\"}]'; echo all=1")
        for tags in ("gone-v1.0.0", "app-v1.0.1 gone-v1.0.0"):
            with self.subTest(tags):
                self.assertEqual(self.step("ci.yml", "select", EVENT="push", TAGS=tags).returncode, 1)

    def wait(self, *indexes):
        """The step wait for the tag app-vault-v1.2.0 at commit c1; each download gets the next index, the last one again."""
        for n, versions in enumerate(indexes, 1):
            (self.tmp / f"index{n}").write_text(json.dumps({"recipes": {"app-vault": versions}}))
        self.fake("gh", f"""echo "$*" >>"{self.tmp}/calls"
[[ $1 == release ]] || exit 0
n=$(grep -c '^release' "{self.tmp}/calls")
cp "{self.tmp}/index$((n < {len(indexes)} ? n : {len(indexes)}))" index.json
""")
        # The second wait ends the step, as the job's timeout does.
        self.fake("sleep", f'echo "sleep $*" >>"{self.tmp}/calls"; [[ $(grep -c "^sleep" "{self.tmp}/calls") -lt 2 ]]')
        code = self.step("release.yml", "published", TAGS="app-vault-v1.2.0", GITHUB_SHA="c1", IDENTITY="id").returncode
        return code, [c.split()[0] for c in (self.tmp / "calls").read_text().splitlines()]

    def test_waits_until_the_index_lists_the_tag(self):
        listed = {"1.2.0": {"source": {"sha": "c1"}, "digest": "sha256:d1", "yanked": None}}
        self.assertEqual(self.wait({"1.1.0": listed["1.2.0"]}, listed), (0, ["release", "sleep", "release", "attestation"]))
        self.assertIn("attestation verify oci://ghcr.io/kadet-hub/recipes/app-vault@sha256:d1 --owner kadet-hub --cert-identity id",
                      (self.tmp / "calls").read_text())

    def test_another_commit_or_a_yanked_version_is_not_published(self):
        for version in ({"source": {"sha": "c0"}, "digest": "sha256:d1"}, {"source": {"sha": "c1"}, "digest": "sha256:d1", "yanked": "broken"}):
            with self.subTest(version):
                (self.tmp / "calls").unlink(missing_ok=True)
                self.assertEqual(self.wait({"1.2.0": version}), (1, ["release", "sleep", "release", "sleep"]))

    def create(self, existing):
        """The step create for app-v1.0.0 and db-v2.0.0 at commit c1, against a fake of GitHub's refs API with these tags."""
        (self.tmp / "refs").write_text("".join(f"{t} {sha}\n" for t, sha in existing.items()))
        self.fake("gh", f"""refs="{self.tmp}/refs"
if [[ $2 == */git/refs ]]; then
  tag=${{4#ref=refs/tags/}}
  grep -q "^$tag " "$refs" && {{ echo 'gh: Reference already exists (HTTP 422)' >&2; exit 1; }}
  echo "$tag ${{6#sha=}}" >>"$refs"; echo "refs/tags/$tag"
else
  line=$(grep "^${{2##*/}} " "$refs") || {{ echo 'gh: Not Found (HTTP 404)' >&2; exit 1; }}
  echo "${{line#* }}"
fi
""")
        code = self.step("release.yml", "tag", TAGS="app-v1.0.0 db-v2.0.0", GITHUB_SHA="c1", GITHUB_REPOSITORY="o/r").returncode
        return code, (self.tmp / "refs").read_text().split()

    def test_tag_creates_missing_tags_and_accepts_its_own(self):
        """RCP-617: a rerun after a partial run finds its first tag at the run's commit."""
        self.assertEqual(self.create({}), (0, ["app-v1.0.0", "c1", "db-v2.0.0", "c1"]))
        self.assertEqual(self.create({"app-v1.0.0": "c1"}), (0, ["app-v1.0.0", "c1", "db-v2.0.0", "c1"]))

    def test_tag_on_another_commit_fails(self):
        self.assertEqual(self.create({"app-v1.0.0": "c0"}), (1, ["app-v1.0.0", "c0"]))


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
