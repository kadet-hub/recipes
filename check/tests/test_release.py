"""RCP-603, RCP-604: the tags release.py finds missing, on a repository and an index of its own."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "release.py"


class Release(unittest.TestCase):
    """app includes db, and app requires operator."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.write("app/init.yml", "classes: [recipes.db]")
        self.readme("app", "1.0", "\nRequires: `operator`\n")
        for name in ("db", "operator"):
            self.write(f"{name}/init.yml", "{}")
            self.readme(name, "1.0")
        self.commit("feat: three recipes")
        self.index = {}
        for name in ("db", "operator", "app"):
            self.git("tag", f"{name}-v1.9.0")
            self.git("tag", f"{name}-v1.10.0")
            self.publish(name, "1.10.0")

    def git(self, *args, **kwargs):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                               "-c", "tag.gpgsign=false", *args],
                              cwd=self.repo, check=True, capture_output=True, text=True, **kwargs).stdout.strip()

    def write(self, path, text):
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def readme(self, name, version, more=""):
        self.write(f"{name}/README.md", f"Source: `oci://example.com/{name}:{version}@sha256:{'0' * 64}`\n{more}")

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-qm", message)

    def publish(self, name, version, **more):
        """The index records the tree without tests/ (REC-13 in kadet-hub/registry)."""
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "GIT_INDEX_FILE": f"{tmp}/index"}
            self.git("read-tree", f"HEAD:{name}", env=env)
            self.git("rm", "-rq", "--cached", "--ignore-unmatch", "tests", env=env)
            tree = self.git("write-tree", env=env)
        self.index.setdefault(name, {})[version] = {"tree": tree, **more}

    def tags(self):
        self.write(".git/index.json", json.dumps({"recipes": self.index}))
        return subprocess.run([sys.executable, str(SCRIPT), ".git/index.json"], cwd=self.repo, check=True,
                              capture_output=True, text=True).stdout.splitlines()

    def test_nothing_to_release(self):
        self.write("app/tests/smoke", "changed")
        self.write("docs/x.md", "changed")
        self.commit("fix(app): smoke test")
        self.assertEqual(self.tags(), [])

    def test_version(self):
        for message, version in (("chore(deps): new digest", "1.10.1"), ("feat(app): option", "1.11.0"),
                                 ("feat(app)!: renamed key", "2.0.0"), ("fix: key\n\nBREAKING CHANGE: renamed", "1.10.1")):
            with self.subTest(message):
                self.write("app/app.yml", message)
                self.commit(message)
                self.assertEqual(self.tags(), [f"app-v{version}"])
                self.git("reset", "-q", "--hard", "HEAD^")

    def test_new_chart_version_is_minor(self):
        self.readme("operator", "1.1")
        self.commit("chore(deps): update the chart")
        self.assertEqual(self.tags(), ["operator-v1.11.0"])

    def test_first_version(self):
        self.write("new/init.yml", "{}")
        self.readme("new", "1.0")
        self.commit("feat: new recipe")
        self.assertEqual(self.tags(), ["new-v1.0.0"])

    def test_parent_waits_for_its_included_recipe(self):
        self.write("db/db.yml", "fix")
        self.commit("fix(db): data loss")
        self.assertEqual(self.tags(), ["db-v1.10.1"])
        self.git("tag", "db-v1.10.1")
        self.assertEqual(self.tags(), [])
        self.publish("db", "1.10.1", yanked="broken")
        self.assertEqual(self.tags(), [])
        self.publish("db", "1.10.1")
        self.assertEqual(self.tags(), ["app-v1.10.1"])

    def test_breaking_change_of_an_included_recipe(self):
        self.write("db/db.yml", "renamed")
        self.commit("feat(db)!: renamed key")
        self.assertEqual(self.tags(), ["db-v2.0.0"])
        self.git("tag", "db-v2.0.0")
        self.publish("db", "2.0.0")
        self.assertEqual(self.tags(), ["app-v2.0.0"])

    def test_older_commit_than_the_newest_tag(self):
        for text in ("first", "second"):
            self.write("app/app.yml", text)
            self.commit(f"fix(app): {text}")
        self.git("tag", "app-v1.10.1")
        self.git("checkout", "-q", "HEAD^")
        self.assertEqual(self.tags(), [])

    def test_waits_for_a_required_recipe(self):
        self.write("operator/x.yml", "fix")
        self.write("app/app.yml", "fix")
        self.commit("fix: both")
        self.assertEqual(self.tags(), ["operator-v1.10.1"])

    def test_required_recipe_alone_releases_no_parent(self):
        self.write("operator/x.yml", "fix")
        self.commit("fix(operator): x")
        self.git("tag", "operator-v1.10.1")
        self.publish("operator", "1.10.1")
        self.assertEqual(self.tags(), [])


if __name__ == "__main__":
    unittest.main()
