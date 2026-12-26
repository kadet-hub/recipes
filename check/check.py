"""check: lint a recipe, or prove it against the chart or release manifest it replaces, or deploy it (compose, design).

  check lint <name>
  check <name> --level renders|deploys|migrates
  check <name> --level renders --compiled <out> [--rendered <file>]   (RCP-34)
  check <name> --level <level> --base <checkout of the base>          (RCP-21)
  check select [<base>]   the recipes CI runs for the change since <base>, every recipe without it (RCP-13a)

Run from the repository root through uv: uv run --locked --project check check/check.py ...
Needs helm, kubectl, kind, docker, oras and gh on PATH (installed pinned by CI).
"""

import argparse
import concurrent.futures
import copy
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

import compare
import lint

VERSION = "0.26.12"
# kapicorp/kapitan master plus open pull requests, built by kadet-hub/kapitan
# (RCP-24). Renovate moves the digest of the tag next (RCP-29).
# renovate: datasource=docker depName=ghcr.io/kadet-hub/kapitan
KAPITAN_NEXT = "ghcr.io/kadet-hub/kapitan:next@sha256:6ce5d23e81c614845b50617b15ea0a8a945506c2f9bca389032188fa24fe32d3"
# The workflow that builds and attests the next image (RCP-29a).
NEXT_IDENTITY = "https://github.com/kadet-hub/kapitan/.github/workflows/next.yml@refs/heads/next"
INDEX = "ghcr.io/kadet-hub/index"
RELEASE_IDENTITY = "https://github.com/kadet-hub/registry/.github/workflows/release.yml@refs/heads/main"
BUILTIN_ROLES = ("view", "edit", "admin")
SYSTEM_NAMESPACES = {"default", "kube-system", "kube-public", "kube-node-lease"}
WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet")
# What a renders proof applies for real of a prerequisite, as of the recipe (RCP-26, RCP-55).
GRANTING_KINDS = ("Namespace", "CustomResourceDefinition", "ServiceAccount", *compare.RBAC_KINDS)
# gateway-api (RCP-55): the Gateway a recipe's tests/target.yml attaches its routes to.
GATEWAY = {
    "apiVersion": "gateway.networking.k8s.io/v1",
    "kind": "Gateway",
    "metadata": {"name": "gateway", "namespace": "gateway"},
    "spec": {
        "gatewayClassName": "cloud-provider-kind",
        "listeners": [{"name": "http", "port": 80, "protocol": "HTTP", "allowedRoutes": {"namespaces": {"from": "All"}}}],
    },
}
GATEWAY_CRDS = ("gateways.gateway.networking.k8s.io", "httproutes.gateway.networking.k8s.io")
# Leftovers of a migration that check does not delete: their deletion takes data with them (RCP-14b).
KEPT_KINDS = ("CustomResourceDefinition", "Namespace", "PersistentVolumeClaim")
# shortcut: kube-proxy reports no sync, so step 6 of Migration waits a fixed time; kind needed up to 1.4 s.
# Raise it when a migration fails right after the Services switch.
SERVICE_SWITCH_WAIT = 10


class Failed(Exception):
    pass


class Loader(yaml.CSafeLoader if hasattr(yaml, "CSafeLoader") else yaml.SafeLoader):  # ty: ignore[unsupported-base]
    """Safe loader that reads the YAML 1.1 value tag "=" as a plain string."""


Loader.add_constructor("tag:yaml.org,2002:value", lambda loader, node: loader.construct_scalar(node))


def load_all(text):
    return compare.unwrap(list(yaml.load_all(text, Loader=Loader)))


def dump_all(objs):
    return yaml.safe_dump_all(objs, sort_keys=False)


def run(cmd, *, cwd=None, env=None, input=None, timeout=900):
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, input=input, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        # RCP-599. The exception carries bytes, also with text=True.
        output = "".join((out or b"").decode(errors="replace")[-3000:] for out in (e.stdout, e.stderr))
        raise Failed(f"{' '.join(map(str, cmd))} timed out after {timeout}s:\n{output}") from None
    if p.returncode:
        raise Failed(f"{' '.join(map(str, cmd))} exited {p.returncode}:\n{p.stdout[-3000:]}{p.stderr[-3000:]}")
    return p.stdout


def retry(call, *args, **kwargs):
    """The call's result, from up to three attempts with 5 and 10 seconds between them (RCP-610)."""
    for wait in (5, 10, None):
        try:
            return call(*args, **kwargs)
        except (Failed, OSError, http.client.HTTPException) as e:
            # Final: a command at its time limit (RCP-599) and an HTTP client error other than 408 and 429.
            final = " timed out after " in str(e).partition("\n")[0] or (
                isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code not in (408, 429))
            if wait is None or final:
                raise
            print(f"retry in {wait}s: {str(e).partition(chr(10))[0]}", file=sys.stderr)
            time.sleep(wait)


def download(url):
    """The body behind a URL or request; a failed read is tried again like a failed connection (RCP-610)."""
    def body():
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read()
    return retry(body)


# Sources


def with_included(recipe):
    """The recipe and the recipes it includes, from the same commit (RCP-49)."""
    return [recipe, *(recipe.parent / name for name in lint.included(recipe))]


def generator_sources(recipe):
    """The ghcr.io/kadet-hub/ dependencies the recipe and the recipes it includes pin."""
    out = []
    for path in [p for r in with_included(recipe) for p in lint.class_files(r)]:
        doc = yaml.safe_load(path.read_text()) or {}
        for dep in ((doc.get("parameters") or {}).get("kapitan") or {}).get("dependencies") or []:
            if (dep["source"], dep["output_path"]) not in out:
                out.append((dep["source"], dep["output_path"]))
    return out


def verify_attestation(ref, identity):
    """gh attestation verify of an oci:// reference, offline against the bundle of its digest in
    $ATTESTATION_BUNDLES when there is one, through the API otherwise (RCP-423)."""
    cmd = ["gh", "attestation", "verify", ref, "--owner", "kadet-hub", "--cert-identity", identity]
    bundles = os.environ.get("ATTESTATION_BUNDLES")
    if bundles and (bundle := Path(bundles) / f"{ref.rpartition('@')[2]}.jsonl").is_file():
        cmd += ["--bundle", str(bundle)]
    retry(run, cmd)


def fetch_generators(recipe, project, work):
    """Pull each generator as the consumers guide verifies it (RCP-27)."""
    index_digest = retry(run, ["oras", "resolve", f"{INDEX}:latest"]).strip()
    verify_attestation(f"oci://{INDEX}@{index_digest}", RELEASE_IDENTITY)
    retry(run, ["oras", "pull", "-o", str(work / "index"), f"{INDEX}@{index_digest}"])
    index = json.loads((work / "index" / "index.json").read_text())
    pulled = []
    for source, output_path in generator_sources(recipe):
        repo, _, digest = source.partition("@")
        name, _, version = repo.removeprefix("ghcr.io/kadet-hub/").partition(":")
        listed = {v: e for v, e in (index["generators"].get(name) or {}).items() if e["digest"] == digest}
        if not listed or (version and version not in listed):
            raise Failed(f"{source}: the attested index {index['serial']} does not list this digest as {version or name}")
        entry = listed[version] if version else next(iter(listed.values()))
        if entry.get("yanked"):
            raise Failed(f"{source}: yanked: {entry['yanked']}")
        ref = f"ghcr.io/kadet-hub/{name}@{digest}"
        verify_attestation(f"oci://{ref}", RELEASE_IDENTITY)
        retry(run, ["oras", "pull", "-o", str(work / "oci" / name), ref])
        target = project / output_path
        target.mkdir(parents=True, exist_ok=True)
        with tarfile.open(work / "oci" / name / f"{name}.tar") as tar:
            tar.extractall(target, filter="data")
        pulled.append(f"{name} {version or '?'} ({digest[:19]}, index serial {index['serial']})")
    return pulled


def fetch_chart(source, work):
    """helm pull by digest; the chart's version must be the one the README names."""
    repo, version, digest = source
    out = work / "chart"
    out.mkdir()
    retry(run, ["helm", "pull", f"oci://{repo}@{digest}", "-d", str(out)])
    (tgz,) = out.glob("*.tgz")
    chart = yaml.safe_load(run(["helm", "show", "chart", str(tgz)]))
    if str(chart.get("version")) != version:
        raise Failed(f"oci://{repo}@{digest} is version {chart.get('version')}, the README names {version}")
    return tgz


def fetch_http_chart(source, work):
    """The archive the repository's index lists for the chart and version; its SHA-256 must be the one
    the README names, and its Chart.yaml must name the chart and version (RCP-23)."""
    repo, name, version, digest = source
    # charts.jetstack.io answers Python's default User-Agent with 403.
    agent = {"User-Agent": f"check/{VERSION}"}
    index = yaml.load(download(urllib.request.Request(f"{repo}/index.yaml", headers=agent)), Loader=Loader)
    entry = next((e for e in (index.get("entries") or {}).get(name) or [] if str(e.get("version")) == version), None)
    if not entry or not entry.get("urls"):
        raise Failed(f"{repo}/index.yaml lists no archive of {name} {version}")
    url = urllib.parse.urljoin(f"{repo}/", entry["urls"][0])
    data = download(urllib.request.Request(url, headers=agent))
    actual = "sha256:" + hashlib.sha256(data).hexdigest()
    if actual != digest:
        raise Failed(f"{url} has {actual}, the README names {digest}")
    out = work / "chart"
    out.mkdir()
    tgz = out / f"{name}-{version}.tgz"
    tgz.write_bytes(data)
    with tarfile.open(tgz) as tar:
        chart = yaml.safe_load(tar.extractfile(f"{name}/Chart.yaml"))
    if (chart.get("name"), str(chart.get("version"))) != (name, version):
        raise Failed(f"{url} is {chart.get('name')} {chart.get('version')}, the README names {name} {version}")
    return tgz


def fetch_compose(source):
    """The compose file at the pinned commit; its SHA-256 must be the one the README names (RCP-23)."""
    repo, commit, path, digest = source
    actual = "sha256:" + hashlib.sha256(download(f"https://raw.githubusercontent.com/{repo}/{commit}/{path}")).hexdigest()
    if actual != digest:
        raise Failed(f"{path} of {repo} at {commit} has {actual}, the README names {digest}")


def fetch_manifest(source, work):
    """The release asset; its SHA-256 must be the one the README names (RCP-23). Returns its objects (RCP-59)."""
    repo, tag, file, digest = source
    data = download(f"https://github.com/{repo}/releases/download/{tag}/{file}")
    actual = "sha256:" + hashlib.sha256(data).hexdigest()
    if actual != digest:
        raise Failed(f"{file} of {repo} release {tag} has {actual}, the README names {digest}")
    (work / "manifest.yaml").write_bytes(data)
    return load_all(data.decode())


def schema_flags(chart):
    """RCP-577: helm 4.3.3 refuses a chart whose values schema has a $ref to another file or a URL."""
    # The schemas helm reads: the chart's own and those of its subcharts, relative to the chart's directory.
    used = re.compile(r"(charts/[^/]+/)*values\.schema\.json").fullmatch
    if chart.is_dir():
        schemas = [p.read_bytes() for p in chart.rglob("values.schema.json") if used(p.relative_to(chart).as_posix())]
    else:
        with tarfile.open(chart) as tar:
            schemas = [tar.extractfile(m).read() for m in tar if m.isfile() and used(m.name.partition("/")[2])]  # ty: ignore[missing-union-attribute] isfile()
    return ["--skip-schema-validation"] if any(re.search(rb'"\$ref"\s*:\s*"[^#"]', s) for s in schemas) else []


def render_chart(name, recipe, tgz, namespace, rendered=None):
    """The chart's objects, and the hooks left out (RCP-25); from helm template's output in rendered if given (RCP-34)."""
    text = rendered.read_text() if rendered else run(
        ["helm", "template", name, str(tgz), "-n", namespace, "-f", str(recipe / "tests/values.yaml"), "--include-crds",
         *schema_flags(tgz)])
    objs, hooks = [], []
    for o in load_all(text):
        if "helm.sh/hook" in ((o.get("metadata") or {}).get("annotations") or {}):
            hooks.append(f"{o['kind']}/{o['metadata']['name']}")
        else:
            objs.append(o)
    return objs, hooks


def build_project(recipe, work):
    project = work / "project"
    for r in with_included(recipe):
        shutil.copytree(r, project / "inventory/classes/recipes" / r.name, ignore=shutil.ignore_patterns("tests"))
    (project / "inventory/targets").mkdir(parents=True)
    shutil.copy(recipe / "tests/target.yml", project / "inventory/targets" / f"{recipe.name}.yml")
    (project / ".kapitan").write_text("global:\n  inventory-backend: omegaconf\n")
    return project


def without(snippet, paths, cls=None):
    """The Include snippet without the parameters at paths and without the class cls."""
    out = copy.deepcopy(snippet)
    out["classes"] = [c for c in out.get("classes") or [] if c != cls]
    for path in paths:
        *parents, key = path.split(".")
        node = out["parameters"]
        for k in parents:
            node = node.get(k) if isinstance(node, dict) else None
        if isinstance(node, dict):
            node.pop(key, None)
    return out


def meta_errors(recipe, work):
    """RCP-262: the Include snippet resolves, and stops without each required path; RCP-263: tests/target.yml
    resolves on each backend of recipe.yaml. Runs `kapitan inventory`, which needs no generator."""
    meta = yaml.safe_load((recipe / lint.META).read_text())
    project = build_project(recipe, work / "meta")
    target = project / "inventory/targets" / f"{recipe.name}.yml"
    kapitan = Path(sys.executable).parent / "kapitan"

    def resolve(text, backend="omegaconf"):
        """None when the target resolves, else Kapitan's output."""
        target.write_text(text)
        p = subprocess.run([str(kapitan), "inventory", "--inventory-backend", backend],
                           cwd=project, capture_output=True, text=True, timeout=900)
        return None if p.returncode == 0 else (p.stdout + p.stderr).strip() or f"exit {p.returncode} without output"

    def last(out):
        return out.splitlines()[-1].strip()[:300]

    errors = []
    tests_target = (recipe / "tests/target.yml").read_text()
    for backend in meta["backends"]:
        if (out := resolve(tests_target, backend)) is not None:
            errors.append(f"tests/target.yml does not resolve on {backend}: {last(out)} (RCP-263)")
    snippet = lint.include_snippet(recipe)
    if (out := resolve(yaml.safe_dump(snippet))) is not None:
        return errors + [f"the Include snippet does not resolve: {last(out)} (RCP-262)"]
    for e in meta["required"]:
        out = resolve(yaml.safe_dump(without(snippet, [e["path"]])))
        if out is None or not re.search(rf"Interpolation key '{re.escape(e['path'])}['.]", out):
            got = "resolves" if out is None else f"fails with {last(out)}"
            errors.append(f"{e['path']} is not required: the Include snippet without it {got} (RCP-262)")
    for option in sorted({e["option"] for e in meta["required"] if "option" in e}):
        paths = [e["path"] for e in meta["required"] if e.get("option") == option]
        if (out := resolve(yaml.safe_dump(without(snippet, paths, f"recipes.{recipe.name}.{option}")))) is not None:
            errors.append(f"the Include snippet without the option {option} and {', '.join(paths)} does not resolve:"
                          f" {last(out)} (RCP-262)")
    return errors


def compiled_files(out, name):
    root = out / "compiled" / name
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def compile_recipe(project, out):
    """Kapitan 0.36.3, the version this check's lock installs: decides the level."""
    kapitan = Path(sys.executable).parent / "kapitan"
    run([str(kapitan), "compile", "--output-path", str(out)], cwd=project)


def compile_error(e, length=None):
    """The line of a failed compile that names the cause, or the command and its time limit (RCP-599)."""
    lines = str(e).strip().splitlines()
    if " timed out after " in lines[0]:
        return lines[0].rstrip(":")
    # Kapitan's last line names the target, an earlier one the cause; with --verbose as "Compile failed: ...".
    return ([line for line in lines if "Compile failed" in line or "Error" in line] or lines)[-1].strip()[:length]


def compile_next(project, out):
    """The kadet-hub/kapitan next image: reported, never decides (RCP-24). It runs only after its
    attestation verified; a failed verification fails the check (RCP-29a)."""
    out.mkdir()
    image, _, digest = KAPITAN_NEXT.partition("@")
    verify_attestation(f"oci://{image.rpartition(':')[0]}@{digest}", NEXT_IDENTITY)
    try:
        run(["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
             "-v", f"{project}:/src:ro,z", "-v", f"{out}:/out:z", KAPITAN_NEXT,
             "compile", "--verbose", "--output-path", "/out"])
    except Failed as e:
        return compile_error(e)
    return None


def base_changes(recipe, base, objs, namespace, work, compiled=None):
    """RCP-21: what changed in the compiled objs against the recipe in base, a checkout of the pull request's
    base, compiled with its own target and generators. Reported, never decides."""
    if compiled:
        return ["not compared, the compiled output is given (RCP-34)"]
    old = base / recipe.name
    if not (old / "init.yml").is_file():
        return [f"no recipe {recipe.name} in the base"]
    if missing := [r.name for r in with_included(old) if not (r / "init.yml").is_file()]:
        return [f"not compared, the base has no recipe {', '.join(missing)} that it includes"]
    sub = work / "base"
    sub.mkdir()
    try:
        project = build_project(old, sub)
        fetch_generators(old, project, sub)
        compile_recipe(project, sub / "out")
    except Failed as e:
        return [f"not compared, the base does not compile: {compile_error(e, 300)}"]
    return compare.changes(objects_of(compiled_files(sub / "out", recipe.name)), objs, namespace) or [
        "same images, permissions, webhooks and host access"]


def objects_of(files):
    objs = []
    for path, data in files.items():
        if path.endswith((".yml", ".yaml")):
            objs += load_all(data.decode())
    return objs


# Clusters


def drop_nulls(value):
    """A null in a manifest leaves the field unset; a server-side apply rejects it instead."""
    if isinstance(value, dict):
        return {k: drop_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [drop_nulls(v) for v in value]
    return value


class Cluster:
    def __init__(self, name, work, image=None):
        self.name = name
        self.kubeconfig = work / f"{name}.kubeconfig"
        self.image = image

    def kubectl(self, *args, input=None, timeout=900):
        return run(["kubectl", "--kubeconfig", str(self.kubeconfig), *args], input=input, timeout=timeout)

    def create(self):
        # RCP-594: Docker Hub limits downloads per address; "pull" alone leaves resolving a tag to Docker Hub.
        hosts = self.kubeconfig.resolve().with_name("docker.io")
        hosts.mkdir(exist_ok=True)
        (hosts / "hosts.toml").write_text('server = "https://registry-1.docker.io"\n\n'
                                          '[host."https://mirror.gcr.io"]\ncapabilities = ["pull"]\n')
        mount = {"hostPath": str(hosts), "containerPath": "/etc/containerd/certs.d/docker.io", "readOnly": True}
        config = {"kind": "Cluster", "apiVersion": "kind.x-k8s.io/v1alpha4",
                  "nodes": [{"role": "control-plane", "extraMounts": [mount]}]}
        cmd = ["kind", "create", "cluster", "--name", self.name, *(["--image", self.image] if self.image else []),
               "--kubeconfig", str(self.kubeconfig), "--wait", "120s", "--config", "-"]
        try:
            run(cmd, input=dump_all([config]))
        except Failed as e:
            # RCP-598: another process took the port between kind's choice and Docker's bind.
            if "port is already allocated" not in str(e):
                raise
            self.delete()
            run(cmd, input=dump_all([config]))

    def delete(self):
        subprocess.run(["kind", "delete", "cluster", "--name", self.name], capture_output=True)

    def apply(self, objs, *flags):
        if not objs:
            return []
        # Server-side: a client-side apply stores the object as an annotation,
        # which the API rejects for CRDs above 256 KiB, such as CloudNativePG's.
        return compare.unwrap([json.loads(self.kubectl(
            "apply", "--server-side", "--field-manager", "check", *flags, "-o", "json", "-f", "-",
            input=dump_all([drop_nulls(o) for o in objs])))])

    def established(self, names, timeout=60):
        """The CRDs once Established; kubectl wait fails while a new CRD's status.conditions is null (RCP-55)."""
        deadline = time.monotonic() + timeout
        while True:
            crds = compare.unwrap([json.loads(self.kubectl("get", *names, "-o", "json"))])
            if all(any(c.get("type") == "Established" and c.get("status") == "True"
                       for c in (o.get("status") or {}).get("conditions") or []) for o in crds):
                return crds
            if time.monotonic() > deadline:
                raise Failed(f"{self.name}: {', '.join(names)} not Established after {timeout}s")
            time.sleep(1)

    def apply_for_real(self, objs, *flags, timeout=60):
        """CRDs first; an apply the API server rejects, such as a webhook not serving yet, again for a minute (RCP-55)."""
        crds = [o for o in objs if o["kind"] == "CustomResourceDefinition"]
        if crds:
            self.apply(crds, *flags)
            self.established([f"crd/{o['metadata']['name']}" for o in crds])
        rest = [o for o in objs if o["kind"] != "CustomResourceDefinition"]
        deadline = time.monotonic() + timeout
        while True:
            try:
                return self.apply(rest, *flags)
            except Failed:
                if time.monotonic() > deadline:
                    raise
                time.sleep(5)

    def wait_aggregation(self, objs, timeout=60):
        """The built-in roles carry the rules of the ClusterRoles that aggregate into them."""
        for role in BUILTIN_ROLES:
            want = [r for o in compare.aggregated(objs, role) for r in o.get("rules") or []]
            deadline = time.monotonic() + timeout
            while True:
                have = json.loads(self.kubectl("get", "clusterrole", role, "-o", "json")).get("rules") or []
                missing = [r for r in want if r not in have]
                if not missing:
                    break
                if time.monotonic() > deadline:
                    raise Failed(f"{self.name}: ClusterRole {role} did not aggregate {missing}")
                time.sleep(1)

    def can_i(self, subject, namespace):
        return compare.normalize_can_i(
            self.kubectl("auth", "can-i", "--list", "-n", namespace, *compare.impersonation(subject))
        )

    def unready_pods(self):
        """RCP-270: kubectl describe and the last 100 log lines of each pod that is neither ready nor completed."""
        try:
            pods = json.loads(self.kubectl("get", "pods", "-A", "-o", "json"))["items"]
        except Failed as e:
            return str(e)
        out = []
        for p in pods:
            status = p.get("status") or {}
            if status.get("phase") == "Succeeded" or any(
                    c.get("type") == "Ready" and c.get("status") == "True" for c in status.get("conditions") or []):
                continue
            ns, name = p["metadata"]["namespace"], p["metadata"]["name"]
            for args in (["describe", "pod"], ["logs", "--all-containers", "--prefix", "--timestamps", "--tail", "100"]):
                # Not run(): logs of a container that has not started exit 1 with the reason, which is the point.
                cmd = f"kubectl {' '.join(args)} -n {ns} {name}"
                try:
                    r = subprocess.run(["kubectl", "--kubeconfig", str(self.kubeconfig), *args, "-n", ns, name],
                                       capture_output=True, text=True, timeout=60)
                    out.append(f"{cmd}:\n{r.stdout}{r.stderr}")
                except subprocess.TimeoutExpired as e:
                    out.append(f"{cmd} timed out after {e.timeout}s")
        return "\n".join(out)


def prepare(cluster, namespaces, namespace):
    """RCP-8: a fresh cluster with every namespace, the target namespace as the context's."""
    cluster.create()
    cluster.apply([{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": n}}
                   for n in sorted(namespaces - SYSTEM_NAMESPACES)])
    cluster.kubectl("config", "set-context", "--current", "--namespace", namespace)


def requirement_order(recipe):
    """The prerequisites of the recipe and its included recipes, each after the ones it requires (RCP-55)."""
    order, seen = [], set()

    def visit(r):
        for name in lint.requires(r) or []:
            if name in seen:
                continue
            seen.add(name)
            if name != lint.GATEWAY_API:
                visit(recipe.parent / name)
            order.append(name)

    for r in with_included(recipe):
        visit(r)
    return order


def reads(recipes):
    """Per recipe, the other recipes its check compiles: those it includes and requires, in turn with theirs
    (RCP-49, RCP-55). Each recipe's files are parsed once."""
    included = {r.name: lint.included(r) for r in recipes}
    # A malformed Requires: line (None) reads every recipe, so a lapse in it never runs fewer recipes.
    names = [r.name for r in recipes]
    entries = {r.name: lint.requires(r) if (r / "README.md").is_file() else [] for r in recipes}
    required = {k: [n for n in (names if v is None else v) if n != lint.GATEWAY_API] for k, v in entries.items()}
    out = {}
    for name in included:
        seen, todo = set(), [name]
        while todo:
            r = todo.pop()
            for n in [r, *included.get(r, [])]:
                if n not in seen:
                    seen.add(n)
                    todo += required.get(n, [])
        out[name] = seen - {name}
    return out


def reached(name, others, changed):
    """Whether a change of the paths reaches the check of recipe name: any file of its own, and of the
    recipes it reads all but tests/, where only tests/target.yml counts (RCP-50 to RCP-50b)."""
    for path in changed:
        top, _, rest = path.partition("/")
        if top == name or top in others and (rest == "tests/target.yml" or not rest.startswith("tests/")):
            return True
    return False


def select(root, changed):
    """The recipes a change of the paths runs, each with its level, and whether that is every recipe:
    for changed None, or a path outside the recipes, docs/ and the root's files (RCP-13, RCP-13a)."""
    recipes = sorted(d for d in root.iterdir() if (d / "init.yml").is_file())
    tops = {p.partition("/")[0] for p in changed or () if "/" in p}
    every = changed is None or bool(tops - {r.name for r in recipes} - {"docs"})
    if not every:
        others = reads(recipes)
        recipes = [r for r in recipes if reached(r.name, others[r.name], changed)]
    # A recipe without a README stays selected, so that its lint names what is missing (RCP-1).
    return [{"name": r.name, "level": lint.readme_fields(r)[1] if (r / "README.md").is_file() else None}
            for r in recipes], every


def prerequisites(recipe, work, compiled=None):
    """RCP-55: the recipes on the Requires lines of the recipe, its included recipes and, in turn,
    of those prerequisites, each once and after what it requires, compiled from its own tests/target.yml."""
    out = []
    for name in requirement_order(recipe):
        if name == lint.GATEWAY_API:
            out.append((name, None, []))
            continue
        if compiled:
            out.append((name, objects_of(compiled_files(compiled, name)), []))
            continue
        sub = work / "requires" / name
        sub.mkdir(parents=True)
        project = build_project(recipe.parent / name, sub)
        notes = fetch_generators(recipe.parent / name, project, sub)
        compile_recipe(project, sub / "out")
        out.append((name, objects_of(compiled_files(sub / "out", name)), notes))
    return out


def install(cluster, prereqs, full):
    """RCP-55: the prerequisites on one cluster, at renders what grants or defines, at deploys all of it."""
    for _, objs, _ in prereqs:
        if objs is None:
            install_gateway_api(cluster, full)
            continue
        if not full:
            objs = [o for o in objs if o["kind"] in GRANTING_KINDS]
        namespaces = sorted({o["metadata"]["namespace"] for o in objs if o["metadata"].get("namespace")} - SYSTEM_NAMESPACES)
        cluster.apply([{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": n}} for n in namespaces])
        cluster.apply_for_real(objs)
        if full:
            wait_rollouts(cluster, objs)


def install_gateway_api(cluster, full):
    """cloud-provider-kind installs the Gateway API CRDs on each kind cluster; at deploys add the Gateway."""
    deadline = time.monotonic() + 180
    while subprocess.run(["kubectl", "--kubeconfig", str(cluster.kubeconfig), "get", *[f"crd/{c}" for c in GATEWAY_CRDS]],
                         capture_output=True).returncode:
        if time.monotonic() > deadline:
            raise Failed(f"{cluster.name}: cloud-provider-kind installed no Gateway API CRDs")
        time.sleep(2)
    cluster.established([f"crd/{c}" for c in GATEWAY_CRDS])
    if full:
        cluster.apply_for_real([{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "gateway"}}, GATEWAY])
        cluster.kubectl("wait", "-n", "gateway", "gateway/gateway", "--for", "condition=Programmed", "--timeout", "180s")


class GatewayProvider:
    """cloud-provider-kind for the duration of a proof that requires gateway-api (RCP-55). It manages every
    kind cluster on the Docker host, so it runs only where check's clusters are the only ones, as in CI."""

    def __init__(self, prereqs, work):
        self.proc = None
        if any(objs is None for _, objs, _ in prereqs):
            self.log = open(work / "cloud-provider-kind.log", "w")
            self.proc = subprocess.Popen(["cloud-provider-kind", "--enable-default-ingress=false"],
                                         stdout=self.log, stderr=subprocess.STDOUT)

    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.log.close()


def wait_rollouts(cluster, objs):
    # NetBox migrates its database on its first start, which took up to 570s on kind (DEC-88).
    for o in objs:
        if o["kind"] in WORKLOADS:
            meta = o["metadata"]
            try:
                cluster.kubectl("rollout", "status", f"{o['kind'].lower()}/{meta['name']}",
                                "-n", meta.get("namespace", "default"), "--timeout", "900s", timeout=960)
            except Failed as e:
                # RCP-270: the cluster is deleted after the run, so the pods' state goes into the error now.
                raise Failed(f"{e}\n{cluster.unready_pods()}") from None


def owned(recipe, objs, work, compiled=None):
    """RCP-49: the parent's objects, and those of each included recipe, which its own tests/target.yml renders."""
    included = {}
    for other in with_included(recipe)[1:]:
        sub = work / "included" / other.name
        if not compiled and not (sub / "out").is_dir():
            sub.mkdir(parents=True)
            project = build_project(other, sub)
            fetch_generators(other, project, sub)
            compile_recipe(project, sub / "out")
        included[other.name] = {(o["kind"], o["metadata"].get("name"))
                                for o in objects_of(compiled_files(compiled or sub / "out", other.name))}
    return partition(objs, included)


def partition(objs, included):
    """The objects whose kind and name an included recipe renders are its own, the rest the parent's."""
    own, parts = [], {name: [] for name in included}
    for o in objs:
        key = (o["kind"], o["metadata"].get("name"))
        owner = next((name for name, keys in included.items() if key in keys), None)
        (parts[owner] if owner else own).append(o)
    return own, parts


def prove_side(cluster, objs, namespaces, namespace, subjects, rbac_namespaces, prereqs=()):
    """RCP-8, RCP-26: the API server's view of one side and what each subject may do."""
    prepare(cluster, namespaces, namespace)
    install(cluster, prereqs, full=False)
    crds = [o for o in objs if o["kind"] == "CustomResourceDefinition"]
    rest = [o for o in objs if o["kind"] != "CustomResourceDefinition"]
    if crds:
        cluster.apply(crds)
        crds = cluster.established([f"crd/{o['metadata']['name']}" for o in crds])
    stored = crds + cluster.apply(rest, "--dry-run=server")
    granting = [o for o in rest if o["kind"] in compare.RBAC_KINDS or o["kind"] == "ServiceAccount"]
    cluster.apply(granting)
    for role in BUILTIN_ROLES:
        cluster.kubectl("create", "clusterrolebinding", f"check-{role}", "--clusterrole", role, "--user", f"check-{role}")
    cluster.wait_aggregation(granting)
    permissions = {}
    for subject in sorted(subjects):
        kind, ns, name = subject
        for n in sorted(rbac_namespaces):
            permissions[f"{kind} {ns + '/' if ns else ''}{name} in {n}"] = cluster.can_i(subject, n)
    for role in BUILTIN_ROLES:
        permissions[f"User check-{role} (bound to {role}) in default"] = cluster.can_i(("User", "", f"check-{role}"), "default")
    return stored, permissions


def deploy(cluster, objs, recipe, prereqs=()):
    """RCP-26: install for real, wait for every workload, run tests/smoke."""
    install(cluster, prereqs, full=True)
    cluster.apply_for_real(objs)
    wait_rollouts(cluster, objs)
    return smoke(cluster, recipe)


def smoke(cluster, recipe):
    # RCP-593: bash reads this file before the script; a failing [[ ]] or grep -q prints nothing itself.
    trap = cluster.kubeconfig.with_name("smoke-trap")
    trap.write_text("set -E\ntrap 'echo \"line $LINENO\" >&2' ERR\n")
    env = {**os.environ, "KUBECONFIG": str(cluster.kubeconfig), "BASH_ENV": str(trap)}
    return run([str((recipe / "tests/smoke").resolve())], cwd=recipe, env=env, timeout=600)


def last_line(out):
    return (out.strip().splitlines() or ["passed"])[-1]


def migration_plan(chart, objs, namespace):
    """RCP-14b: the chart's Deployments whose selector the recipe changes, and the chart's objects under a name
    the recipe does not use, split into those to delete and those to keep. An object without a namespace is keyed
    by the release's, on both sides alike."""
    def key(o):
        return o["kind"], o["metadata"].get("namespace") or namespace, o["metadata"]["name"]

    ours = {key(o): o for o in objs}
    changed = [o for o in chart if o["kind"] == "Deployment" and key(o) in ours
               and ours[key(o)]["spec"]["selector"] != o["spec"]["selector"]]
    leftovers = [o for o in chart if key(o) not in ours]
    return changed, [o for o in leftovers if o["kind"] not in KEPT_KINDS], [o for o in leftovers if o["kind"] in KEPT_KINDS]


def stubs(objs):
    """Each object with only what identifies it."""
    return [{"apiVersion": o["apiVersion"], "kind": o["kind"],
             "metadata": {k: v for k, v in o["metadata"].items() if k in ("name", "namespace")}} for o in objs]


def helm_labelled(cluster):
    """RCP-14a: every object of every resource type the API server lists that carries Helm's label."""
    kinds = cluster.kubectl("api-resources", "--verbs=list", "-o", "name").split()
    return cluster.kubectl("get", ",".join(kinds), "-A", "-l", "app.kubernetes.io/managed-by=Helm", "-o", "name").split()


def migrate(cluster, tgz, chart, objs, recipe, namespace, namespaces, prereqs, say):
    """RCP-14: helm installs the chart, then the steps of Migration replace the release by the recipe while
    tests/smoke runs before, in a loop during, and after them. Returns whether the proof failed."""
    changed, leftovers, kept = migration_plan(chart, objs, namespace)
    for o in changed:
        say(f"migrates: selector changed: Deployment/{o['metadata']['name']}")
    for o in leftovers:
        say(f"migrates: leftover: {o['kind']}/{o['metadata']['name']}")
    for o in kept:
        say(f"migrates: leftover kept, it holds data: {o['kind']}/{o['metadata']['name']}")
    prepare(cluster, namespaces, namespace)
    install(cluster, prereqs, full=True)
    run(["helm", "install", recipe.name, str(tgz), "-n", namespace, "-f", str(recipe / "tests/values.yaml"),
         *schema_flags(tgz), "--wait", "--timeout", "900s", "--kubeconfig", str(cluster.kubeconfig)], timeout=960)
    helm = run(["helm", "version", "--short"]).strip()
    say(f"migrates: chart installed with helm {helm}, smoke before: {last_line(smoke(cluster, recipe))}")

    stop, runs = threading.Event(), []

    def repeat():
        # One run after the other until the steps end, at least one.
        while True:
            try:
                smoke(cluster, recipe)
                runs.append(None)
            except Exception as e:  # also a run that timed out: the thread must not end without a verdict
                runs.append(f"{type(e).__name__}: {e}")
            if stop.is_set():
                return

    during = threading.Thread(target=repeat, daemon=True)
    during.start()
    try:
        cluster.kubectl("delete", "secret", "-n", namespace, "-l", f"owner=helm,name={recipe.name}")
        orphans = []
        for o in changed:
            ns, name = o["metadata"].get("namespace") or namespace, o["metadata"]["name"]
            replicasets = json.loads(cluster.kubectl("get", "replicasets", "-n", ns, "-o", "json"))["items"]
            orphans += [(ns, rs["metadata"]["name"]) for rs in replicasets
                        if any(r["kind"] == "Deployment" and r["name"] == name for r in rs["metadata"].get("ownerReferences") or [])]
            cluster.kubectl("delete", "deployment", name, "-n", ns, "--cascade=orphan")
        rest = [o for o in objs if o["kind"] != "Service"]
        # RCP-595: without the CA, the API server rejects each request a new webhook configuration matches.
        cas = {(o["kind"], webhook["name"]): webhook["clientConfig"].get("caBundle")
               for o in leftovers if o["kind"].endswith("WebhookConfiguration")
               for webhook in json.loads(cluster.kubectl("get", o["kind"], o["metadata"]["name"], "-o", "json"))["webhooks"]}
        named = {(o["kind"], o["metadata"]["name"]) for o in chart}
        first = copy.deepcopy(rest)
        for o in first:
            if (o["kind"], o["metadata"]["name"]) not in named:
                for webhook in o.get("webhooks", []):
                    if ca := cas.get((o["kind"], webhook["name"])):
                        webhook["clientConfig"]["caBundle"] = ca
        cluster.apply_for_real(first, "--force-conflicts")
        wait_rollouts(cluster, rest)
        cluster.apply([o for o in objs if o["kind"] == "Service"], "--force-conflicts")
        # helm 4 owns its fields as the manager helm; an apply as helm without them removes those only it set.
        cluster.kubectl("apply", "--server-side", "--field-manager", "helm", "-f", "-", input=dump_all(stubs(objs + kept)))
        wait_rollouts(cluster, rest)
        time.sleep(SERVICE_SWITCH_WAIT)
        for ns, name in orphans:
            cluster.kubectl("delete", "replicaset", name, "-n", ns, "--cascade=foreground")
        if leftovers:
            cluster.kubectl("delete", "--ignore-not-found", "-f", "-", input=dump_all(stubs(leftovers)))
    finally:
        stop.set()
    during.join()

    failures = [e for e in runs if e]
    failed = bool(failures)
    if failures:
        say(f"migrates: smoke during the steps failed in {len(failures)} of {len(runs)} runs, first: {failures[0]}")
    else:
        say(f"migrates: smoke during the steps: {len(runs)} runs passed")
    say(f"migrates: smoke after: {last_line(smoke(cluster, recipe))}")
    labelled = helm_labelled(cluster)
    for name in labelled:
        failed = True
        say(f"migrates: labelled app.kubernetes.io/managed-by: Helm: {name}")
    if not labelled:
        say("migrates: no object labelled app.kubernetes.io/managed-by: Helm")
    return failed


# Commands


def cmd_lint(recipe, work, compiled=None, rendered=None):
    errors = lint.lint_files(recipe)
    if not errors and not compiled:
        errors = meta_errors(recipe, work)  # with --compiled, check runs no Kapitan (RCP-34)
    if errors:
        return errors, []
    source, _ = lint.readme_fields(recipe)
    namespace = yaml.safe_load((recipe / "tests/target.yml").read_text())["parameters"]["namespace"]
    notes = []
    if compiled:
        for name in [r.name for r in with_included(recipe)] + requirement_order(recipe):
            if name != lint.GATEWAY_API and not (compiled / "compiled" / name).is_dir():
                raise Failed(f"{compiled / 'compiled' / name}: no compiled output of {name} (RCP-34)")
    else:
        project = build_project(recipe, work)
        notes = fetch_generators(recipe, project, work)
        compile_recipe(project, work / "out")
    objs = objects_of(compiled_files(compiled or work / "out", recipe.name))
    own, parts = owned(recipe, objs, work, compiled)
    errors = []
    for other, other_objs in parts.items():
        errors += lint.lint_output(other, other_objs, {o["metadata"]["name"] for o in other_objs})
    if source[0] == "compose":
        if not compiled:
            fetch_compose(source[1])
        return errors + lint.lint_output(recipe.name, own, set()) + lint.lint_compose_output(own), notes
    if source[0] == "design":
        return errors + lint.lint_output(recipe.name, own, set()) + lint.lint_design_output(own, source[1]), notes
    if source[0] == "manifest":
        manifest = load_all(rendered.read_text()) if rendered else fetch_manifest(source[1], work)
        return errors + lint.lint_output(recipe.name, own, {o["metadata"]["name"] for o in manifest}), notes
    tgz = None
    if not rendered:
        tgz = fetch_http_chart(source[1], work) if source[0] == "http" else fetch_chart(source[1], work)
    chart, _ = render_chart(recipe.name, recipe, tgz, namespace, rendered)
    return errors + lint.lint_output(recipe.name, own, {o["metadata"]["name"] for o in chart}), notes


def cmd_check(recipe, level, work, keep, compiled=None, rendered=None, node_image=None, base=None):
    report, failed = [], False

    def say(line=""):
        report.append(line)
        print(line, flush=True)

    errors, notes = cmd_lint(recipe, work, compiled, rendered)
    say(f"check {VERSION}: {recipe.name} at level {level}")
    for n in notes:
        say(f"generator: {n}, attestation and index verified")
    if errors:
        for e in errors:
            say(f"lint: {e}")
        return report, True
    say(f"node image: {node_image or 'kind default'}")
    (kind, source), _ = lint.readme_fields(recipe)
    namespace = yaml.safe_load((recipe / "tests/target.yml").read_text())["parameters"]["namespace"]
    chart = None
    if kind == "compose":
        if level == "migrates":
            say("migrates: a compose source has no level migrates (RCP-38)")
            return report, True
        say(f"compose: https://github.com/{source[0]}/blob/{source[1]}/{source[2]}, {source[3]} "
            + ("not verified by check" if compiled else "verified"))
    elif kind == "design":
        if level == "migrates":
            say("migrates: a designed recipe has no level migrates (RCP-44)")
            return report, True
        say(f"image: {source[0]}:{source[1]}@{source[2]}, run by the recipe")
    elif kind == "manifest":
        if level == "migrates":
            say("migrates: a release manifest is not installed with helm and has no level migrates (RCP-14)")
            return report, True
        say(f"manifest: https://github.com/{source[0]}/releases/download/{source[1]}/{source[2]}, "
            + (f"given in {rendered}, not verified by check" if rendered else f"{source[3]} verified"))
        chart = load_all((rendered or work / "manifest.yaml").read_text())
    else:
        ref = "{}/{}:{}@{}".format(*source) if kind == "http" else "oci://{}:{}@{}".format(*source)
        say(f"chart: {ref}, " + (f"rendered output given in {rendered}, not verified by check" if rendered else "values tests/values.yaml"))
        tgz = None if rendered else next((work / "chart").glob("*.tgz"))
        chart, hooks = render_chart(recipe.name, recipe, tgz, namespace, rendered)
        readme = (recipe / "README.md").read_text()
        for h in hooks:
            listed = f"`{h}`" in readme
            failed |= not listed
            say(f"hook left out: {h}" + ("" if listed else " NOT LISTED in README.md (RCP-25)"))
    objs = objects_of(compiled_files(compiled or work / "out", recipe.name))
    if compiled:
        say(f"compiled: given in {compiled}, generators not verified by check")
    if base:
        for line in base_changes(recipe, base, objs, namespace, work, compiled):
            say(f"base: {line}")
    prereqs = prerequisites(recipe, work, compiled)
    for name, prereq_objs, prereq_notes in prereqs:
        if prereq_objs is None:
            say(f"requires: {name}, cloud-provider-kind with the Gateway gateway/gateway, installed before the proof")
            continue
        say(f"requires: {name}, {len(prereq_objs)} objects, installed before the proof")
        for n in prereq_notes:
            say(f"requires: {name}: generator: {n}, attestation and index verified")
    gateways = GatewayProvider(prereqs, work)
    try:
        failed = proof(recipe, level, work, keep, say, kind, source, namespace, objs, prereqs, chart, failed, compiled, node_image)
    finally:
        gateways.stop()
    return report, failed


def proof(recipe, level, work, keep, say, kind, source, namespace, objs, prereqs, chart, failed, compiled=None, node_image=None):
    if compiled:
        say(f"kapitan next ({KAPITAN_NEXT}): not compiled, the compiled output is given (RCP-34)")
    elif next_error := compile_next(work / "project", work / "next"):
        say(f"kapitan next ({KAPITAN_NEXT}): compile failed, not deciding: {next_error}")
    else:
        files = compiled_files(work / "out", recipe.name)
        other = compiled_files(work / "next", recipe.name)
        changed = sorted(p for p in set(files) | set(other) if files.get(p) != other.get(p))
        say(f"kapitan next ({KAPITAN_NEXT}): "
            + (f"output differs in {', '.join(changed)}, not deciding" if changed else "same output as 0.36.3"))

    every = objs
    objs, parts = owned(recipe, every, work, compiled)
    for other, other_objs in parts.items():
        for o in other_objs:
            say(f"included {other}: `{o['kind']}/{o['metadata']['name']}`")

    if kind in ("compose", "design"):
        # RCP-38, RCP-44: lint checked RBAC and selectors; one cluster, at renders the apply of RCP-26 with
        # nothing to compare, at deploys the recipe deployed for real.
        cluster = Cluster(f"check-{recipe.name}-{os.getpid()}"[:50], work, node_image)
        namespaces = {namespace} | {o["metadata"]["namespace"] for o in every if o["metadata"].get("namespace")}
        try:
            if level == "renders":
                prove_side(cluster, every, namespaces, namespace, set(), set(), prereqs)
                say("renders: passed")
            else:
                prepare(cluster, namespaces, namespace)
                say("smoke: " + (deploy(cluster, every, recipe, prereqs).strip().splitlines() or ["passed"])[-1])
                say("deploys: passed")
        finally:
            if not keep:
                cluster.delete()
        return failed

    subjects = compare.rbac_subjects(chart) | compare.rbac_subjects(objs)
    rbac_ns = compare.rbac_namespaces(chart + objs, subjects, namespace)
    namespaces = {namespace} | {o["metadata"]["namespace"] for o in chart + every if o["metadata"].get("namespace")}
    clusters = {side: Cluster(f"check-{recipe.name}-{side}-{os.getpid()}"[:50], work, node_image) for side in ("chart", "recipe")}
    try:
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            futures = {side: pool.submit(prove_side, clusters[side], side_objs, namespaces, namespace, subjects, rbac_ns, prereqs)
                       for side, side_objs in (("chart", chart), ("recipe", objs))}
            (chart_stored, chart_perms), (recipe_stored, recipe_perms) = (futures[s].result() for s in ("chart", "recipe"))

        result = compare.compare(chart_stored, recipe_stored)
        say(f"objects outside RBAC: chart {result['objects'][0]}, recipe {result['objects'][1]}")
        for i in result["only_chart"]:
            failed = True
            say(f"only in the chart: {i}")
        for i in result["only_recipe"]:
            failed = True
            say(f"only in the recipe: {i}")
        for i in result["referenced_secrets"]:
            say(f"difference: {compare.REFERENCED_SECRET}: {i} only in the recipe, read by the chart's pods")
        for d in result["differences"]:
            failed |= not d.cls
            say(f"difference: {d}")
        for e in result["selector_errors"]:
            failed = True
            say(f"selector: {e}")
        if not result["selector_errors"]:
            say(f"selectors: {result['selection_equal']} select the same objects on both sides")
        perm_diff = compare.diff_permissions(chart_perms, recipe_perms)
        for line in perm_diff:
            failed = True
            say(f"permissions: {line}")
        if not perm_diff:
            say(f"permissions: equal for {len(subjects)} subjects in {', '.join(sorted(rbac_ns))}"
                f" and for users bound to {', '.join(BUILTIN_ROLES)}")
        for label in compare.untested_aggregation(chart + objs):
            say(f"permissions: not tested on kind: {label}")
        if not failed:
            say("renders: passed")
        if level in ("deploys", "migrates") and not failed:
            say("smoke: " + (deploy(clusters["recipe"], every, recipe, prereqs).strip().splitlines() or ["passed"])[-1])
            say("deploys: passed")
        if level == "migrates" and not failed:
            clusters["migrates"] = Cluster(f"check-{recipe.name}-migrates-{os.getpid()}"[:50], work, node_image)
            tgz = next((work / "chart").glob("*.tgz"))
            failed = migrate(clusters["migrates"], tgz, chart, every, recipe, namespace, namespaces, prereqs, say)
            if not failed:
                say("migrates: passed")
    finally:
        if not keep:
            for c in clusters.values():
                c.delete()
    return failed


def main(argv=None):
    parser = argparse.ArgumentParser(prog="check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("args", nargs="+", metavar="lint <name> | <name>")
    parser.add_argument("--level", choices=lint.LEVELS, default="renders")
    parser.add_argument("--report", type=Path, help="also write the report to this file")
    parser.add_argument("--keep", action="store_true", help="keep the kind clusters and the work directory")
    parser.add_argument("--node-image", metavar="IMAGE", help="kind node image of the clusters, kind's default without it (RCP-70)")
    parser.add_argument("--compiled", type=Path, metavar="OUT",
                        help="Kapitan output path with compiled/<recipe>/ of the recipe, its included recipes and prerequisites (RCP-34)")
    parser.add_argument("--rendered", type=Path, metavar="FILE",
                        help="helm template's output of the chart, or the release manifest (RCP-34)")
    parser.add_argument("--base", type=Path, metavar="DIR",
                        help="checkout of the pull request's base: report what changed against its recipe (RCP-21)")
    args = parser.parse_args(argv)
    if args.args[0] == "select" and len(args.args) <= 2:
        # The changed files of HEAD against <base>, at old and new path of a move, unquoted; every recipe without it.
        diff = ["git", "diff", "--name-only", "--no-renames", "-z", *args.args[1:], "HEAD"]
        recipes, every = select(Path.cwd(), run(diff).split("\0")[:-1] if len(args.args) == 2 else None)
        print(f"recipes={json.dumps(recipes, separators=(',', ':'))}")
        print(f"all={'1' if every else ''}")
        return 0
    if args.args[0] == "lint" and len(args.args) == 2:
        mode, name = "lint", args.args[1]
    elif len(args.args) == 1:
        mode, name = "check", args.args[0]
    else:
        parser.error("usage: check lint <name> | check <name> --level <level>")
    recipe = Path(name.rstrip("/")).resolve()
    if not (recipe / "init.yml").is_file():
        parser.error(f"{name}: not a recipe directory")
    if args.compiled or args.rendered:
        source = (recipe / "README.md").is_file() and lint.readme_fields(recipe)[0]
        unrendered = bool(source) and source[0] in ("compose", "design")
        if mode == "lint" or args.level != "renders" or not args.compiled or bool(args.rendered) == unrendered:
            parser.error("--compiled goes with check <name> --level renders, and --rendered with it unless"
                         " the recipe is a compose source or designed (RCP-34)")
    work = Path(tempfile.mkdtemp(prefix="check-"))
    try:
        if mode == "lint":
            errors, _ = cmd_lint(recipe, work)
            for e in errors:
                print(f"lint: {e}")
            for w in [] if errors else lint.lint_warnings(recipe):
                print(f"lint: warning: {w}")
            print(f"lint: {recipe.name}: " + ("failed" if errors else "passed"))
            return 1 if errors else 0
        report, failed = cmd_check(recipe, args.level, work, args.keep, args.compiled, args.rendered, args.node_image,
                                   args.base and args.base.resolve())
        if args.report:
            args.report.write_text("\n".join(report) + "\n")
        return 1 if failed else 0
    except (Failed, subprocess.TimeoutExpired, OSError, http.client.HTTPException) as e:
        print(f"error: {e}", file=sys.stderr)
        if args.report:
            args.report.write_text(f"error: {e}\n")
        return 2
    finally:
        if args.keep:
            print(f"work directory: {work}", file=sys.stderr)
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
