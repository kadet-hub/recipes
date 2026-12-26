"""release: the version tags main is missing (RCP-603, RCP-604).

  release <index.json>   one tag per line, for the registry's index of published versions

Run from the repository root through uv: uv run --locked --project check check/release.py ...
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import check
import lint

SOURCE = re.compile(r"^Source: `([^`@]+)", re.M)


def git(*args, **kwargs):
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE, text=True, **kwargs).stdout


def published_tree(name):
    """The tree the index records for the recipe as it is at HEAD: its directory without tests/."""
    entries = [e for e in git("ls-tree", f"HEAD:{name}").splitlines() if not e.endswith("\ttests")]
    return git("mktree", input="\n".join(entries) + "\n").strip()


def bump(name, version, paths):
    """The version after this one, from the commit subjects and the README's Source line since its tag (RCP-604)."""
    tag = f"{name}-v{'.'.join(map(str, version))}"
    subjects = git("log", "--format=%s", f"{tag}..HEAD", "--", *paths).splitlines()
    kinds = [re.match(r"(\w+)(?:\([^)]*\))?(!?):", s) for s in subjects]
    major, minor, patch = version
    if any(k and k[2] for k in kinds):
        return major + 1, 0, 0
    sources = {SOURCE.findall(git("show", f"{rev}:{name}/README.md"))[0] for rev in (tag, "HEAD")}
    if any(k and k[1] == "feat" for k in kinds) or len(sources) > 1:
        return major, minor + 1, 0
    return major, minor, patch + 1


def missing(root, index):
    """The tags to create at HEAD. A recipe waits until all it reads is published as it is at HEAD."""
    recipes = sorted(d for d in root.iterdir() if (d / "init.yml").is_file())
    reads = check.reads(recipes)
    trees = {n: {v["tree"] for v in versions.values() if not v.get("yanked")} for n, versions in index.items()}
    tags = git("tag").splitlines()
    for recipe in recipes:
        name = recipe.name
        found = [re.fullmatch(re.escape(name) + r"-v(\d+)\.(\d+)\.(\d+)", t) for t in tags]
        version = max((tuple(map(int, m.groups())) for m in found if m), default=None)
        content = [name, *lint.included(recipe)]
        paths = [*content, *[f":!{c}/tests" for c in content]]
        if version:
            tag = f"{name}-v{'.'.join(map(str, version))}"
            ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", tag, "HEAD"])
            if ancestor.returncode == 1:
                continue
            ancestor.check_returncode()
            if not git("diff", "--name-only", tag, "HEAD", "--", *paths):
                continue
        waiting = sorted(n for n in reads[name] if published_tree(n) not in trees.get(n, ()))
        if waiting:
            print(f"{name} waits for {', '.join(waiting)}", file=sys.stderr)
            continue
        yield f"{name}-v{'.'.join(map(str, bump(name, version, paths) if version else (1, 0, 0)))}"


if __name__ == "__main__":
    for new in missing(Path.cwd(), json.loads(Path(sys.argv[1]).read_text())["recipes"]):
        print(new)
