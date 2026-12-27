#!/usr/bin/env bash
# The negative and positive cases of RCP-613, RCP-614 and RCP-616, run by the CI job test.
# GITLEAKS names the gitleaks binary. Run from the repository root.
set -euo pipefail

root=$PWD
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }

# leaks <expected exit code> <case>: scan as staged changes what $tmp/repo holds with the configuration $tmp/repo/.gitleaks.toml.
leaks() {
  local status=0
  git -C "$tmp/repo" add -A
  "$GITLEAKS" git --staged --redact --no-banner -v "$tmp/repo" || status=$?
  [[ $status == "$1" ]] || fail "$2: gitleaks exited $status, expected $1"
  echo "ok: $2 (gitleaks exit $status)"
}
fresh() {
  rm -rf "$tmp/repo"
  git init -q "$tmp/repo"
  cp "$root/.gitleaks.toml" "$tmp/repo/"
}
random() { head -c 512 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9' | head -c 36; }

echo "## RCP-614: a made-up key fails, one marked as a dummy of a smoke test passes"
fresh
mkdir -p "$tmp/repo/app/tests"
printf 'api_key: "ghp_%s"\n' "$(random)" >"$tmp/repo/app/tests/target.yml"
leaks 1 "made-up key"
printf 'api_key: "smoke-%s"\n' "$(random)" >"$tmp/repo/app/tests/target.yml"
leaks 0 "dummy key"

echo "## RCP-614: the history scan of the CI job reads the only commit of a one-commit repository"
fresh
printf 'api_key: "ghp_%s"\n' "$(random)" >"$tmp/repo/target.yml"
git -C "$tmp/repo" add -A
git -C "$tmp/repo" -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false commit -qm one
[[ $(git -C "$tmp/repo" rev-list --count HEAD) == 1 ]] || fail "not a one-commit repository"
status=0
"$GITLEAKS" git --log-opts=HEAD --redact --no-banner -v "$tmp/repo" || status=$?
[[ $status == 1 ]] || fail "one-commit history: gitleaks exited $status, expected 1"
echo "ok: one-commit history (gitleaks exit $status)"

echo "## RCP-614: the entry for stalwart's test user is anchored at the secret, not at the line, and is used"
fresh
mkdir -p "$tmp/repo/stalwart/tests"
cp "$root/stalwart/tests/smoke" "$tmp/repo/stalwart/tests/"
leaks 0 "stalwart smoke test with the entry"
grep -vF 'b@\$domain' "$root/.gitleaks.toml" >"$tmp/repo/.gitleaks.toml"
leaks 1 "stalwart smoke test without the entry"

echo "## RCP-613: ty reports a type error in a function nothing calls"
mkdir "$tmp/check"
tar -C "$root/check" --exclude=.venv --exclude=__pycache__ -cf - . | tar -C "$tmp/check" -xf -
printf '\n\ndef _typo() -> int:\n    return "x"\n' >>"$tmp/check/release.py"
status=0
uv run --locked --project "$root/check" --group lint ty check --project "$tmp/check" >"$tmp/ty.txt" 2>&1 || status=$?
cat "$tmp/ty.txt"
[[ $status == 1 ]] && grep -q 'invalid-explicit-return' "$tmp/ty.txt" || fail "ty exited $status"
echo "ok: uncalled _typo (ty exit $status)"

echo "## RCP-616: git check-ignore matches compiled/x where compiled/ does not exist"
git init -q "$tmp/ignore"
cp "$root/.gitignore" "$tmp/ignore/"
git -C "$tmp/ignore" check-ignore -v .env compiled/x >"$tmp/ignore.txt" || fail "check-ignore exited $?"
cat "$tmp/ignore.txt"
[[ $(cut -f2 "$tmp/ignore.txt") == $'.env\ncompiled/x' ]] || fail "not both paths ignored"
echo "ok: both ignored"
