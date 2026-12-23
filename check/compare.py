"""Object comparison of the chart side and the recipe side (RCP-9 to RCP-12).

Pure functions on lists of Kubernetes objects as the API server returns them,
so the tests run without a cluster.
"""

import copy
import json
import re
from dataclasses import dataclass

MISSING = "<unset>"

DROP_METADATA = ("uid", "resourceVersion", "creationTimestamp", "managedFields", "generation")
DROP_LABELS = {
    "app.kubernetes.io/managed-by",
    "app.kubernetes.io/version",
    "app",
    "name",
    "app.kubernetes.io/name",
    "app.kubernetes.io/instance",
    "app.kubernetes.io/component",
    "app.kubernetes.io/part-of",
    "chart",
    "release",
    "heritage",
    "component",
}
# The API server adds these to a Job's pod template, the UIDs differ on each side.
JOB_LABELS = {"controller-uid", "batch.kubernetes.io/controller-uid", "job-name", "batch.kubernetes.io/job-name"}
DROP_ANNOTATIONS = {"kubectl.kubernetes.io/last-applied-configuration"}
HELM_PREFIXES = ("helm.sh/", "meta.helm.sh/")
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}")

WORKLOAD_KINDS = {"Deployment", "StatefulSet", "DaemonSet", "ReplicaSet", "Job"}
RBAC_KINDS = {"Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding"}
WEBHOOK_KINDS = {"MutatingWebhookConfiguration", "ValidatingWebhookConfiguration"}

SELECTOR_SCHEME = "Selector scheme"
EXPLICIT_DEFAULT = "Explicit default"
PORT_BY_NAME = "Port by name"
DERIVED_NAME = "Derived name"
REFERENCED_SECRET = "Referenced Secret"


def ident(obj):
    """Kind/namespace/name, the key both sides are paired by."""
    meta = obj.get("metadata", {})
    group = obj.get("apiVersion", "").rpartition("/")[0]
    kind = f"{obj.get('kind')}.{group}" if group else obj.get("kind")
    return "/".join(p for p in (kind, meta.get("namespace"), meta.get("name")) if p)


def unwrap(docs):
    """Objects from documents that may be a kind: List."""
    out = []
    for doc in docs:
        if not doc:
            continue
        if doc.get("kind") == "List" or (doc.get("kind", "").endswith("List") and "items" in doc):
            out += [o for o in doc.get("items") or [] if o]
        else:
            out.append(doc)
    return out


def pod_templates(obj):
    """The pod templates of a workload, with the path to each. A custom resource's spec.template can be a string (RCP-600)."""
    spec = obj.get("spec") or {}
    if isinstance(spec.get("template"), dict):
        yield ["spec", "template"], spec["template"]
    job = (spec.get("jobTemplate") or {}).get("spec") or {}
    if isinstance(job.get("template"), dict):
        yield ["spec", "jobTemplate", "spec", "template"], job["template"]


def _clean_metadata(meta, drop=frozenset()):
    labels = {
        k: v
        for k, v in (meta.get("labels") or {}).items()
        if k not in DROP_LABELS and k not in drop and not k.startswith(HELM_PREFIXES)
    }
    annotations = {
        k: v
        for k, v in (meta.get("annotations") or {}).items()
        if k not in DROP_ANNOTATIONS and not k.startswith(HELM_PREFIXES)
    }
    for key, value in (("labels", labels), ("annotations", annotations)):
        if value:
            meta[key] = value
        else:
            meta.pop(key, None)


def normalize(obj, side):
    """RCP-9: drop exactly the listed fields and nothing else."""
    obj = copy.deepcopy(obj)
    obj.pop("status", None)
    meta = obj.setdefault("metadata", {})
    for key in DROP_METADATA:
        meta.pop(key, None)
    generated = JOB_LABELS if obj.get("kind") == "Job" else frozenset()
    # A Job without labels of its own gets its template's, the generated ones included.
    template_labels = [(template.get("metadata") or {}).get("labels") for _, template in pod_templates(obj)]
    _clean_metadata(meta, generated if meta.get("labels") in template_labels else frozenset())
    for _, template in pod_templates(obj):
        _clean_metadata(template.setdefault("metadata", {}), generated)
        if not template["metadata"]:
            del template["metadata"]
        if side == "recipe":
            pod = template.get("spec") or {}
            for key in ("initContainers", "containers"):
                for container in pod.get(key) or []:
                    if "image" in container:
                        container["image"] = DIGEST.sub("", container["image"])
                    if "args" in container:
                        container["args"] = [DIGEST.sub("", a) for a in container["args"]]
                    for e in container.get("env") or []:
                        if e.get("value"):
                            e["value"] = DIGEST.sub("", e["value"])
    # A custom resource's image, such as a Prometheus's, which the operator runs.
    if side == "recipe" and isinstance((obj.get("spec") or {}).get("image"), str):
        obj["spec"]["image"] = DIGEST.sub("", obj["spec"]["image"])
    if obj.get("kind") == "Secret":
        for key in ("data", "stringData"):
            if key in obj:
                obj[key] = {k: "" for k in obj[key]}
    if not meta:
        del obj["metadata"]
    return obj


# Label selectors


def matches(selector, labels):
    """A LabelSelector (matchLabels/matchExpressions) or a plain map against labels."""
    if selector is None:
        return False
    labels = labels or {}
    if "matchLabels" in selector or "matchExpressions" in selector:
        plain = selector.get("matchLabels") or {}
        expressions = selector.get("matchExpressions") or []
    else:
        plain, expressions = selector, []
    if any(labels.get(k) != v for k, v in plain.items()):
        return False
    for e in expressions:
        key, op, values = e["key"], e["operator"], e.get("values") or []
        if op == "In" and labels.get(key) not in values:
            return False
        if op == "NotIn" and key in labels and labels[key] in values:
            return False
        if op == "Exists" and key not in labels:
            return False
        if op == "DoesNotExist" and key in labels:
            return False
    return True


def _namespace(obj):
    return obj.get("metadata", {}).get("namespace")


def _pod_labels(obj):
    for _, template in pod_templates(obj):
        return (template.get("metadata") or {}).get("labels") or {}
    return {}


def selections(objs):
    """What each selector selects, by object ident: RCP-10.

    Returns ({ident: set of selected idents}, [errors]). A workload that does
    not select its own pods is an error on its own.
    """
    workloads = [o for o in objs if o.get("kind") in WORKLOAD_KINDS]
    services = [o for o in objs if o.get("kind") == "Service"]
    selected, errors = {}, []
    for w in workloads:
        selector = (w.get("spec") or {}).get("selector")
        if w.get("kind") == "Job" and selector is None:
            continue
        if not matches(selector, _pod_labels(w)):
            errors.append(f"{ident(w)}: selector does not select its own pods")
    for o in objs:
        kind, spec = o.get("kind"), o.get("spec") or {}
        if kind == "Service" and spec.get("selector"):
            selector, pool = spec["selector"], workloads
        elif kind == "NetworkPolicy":
            selector, pool = spec.get("podSelector"), workloads
        elif kind == "PodDisruptionBudget":
            selector, pool = spec.get("selector"), workloads
        elif kind == "ServiceMonitor":
            selector, pool = spec.get("selector"), services
        else:
            continue
        if kind == "ServiceMonitor":
            names = (spec.get("namespaceSelector") or {}).get("matchNames")
            any_ns = (spec.get("namespaceSelector") or {}).get("any")
            in_scope = lambda t: any_ns or _namespace(t) in (names or [_namespace(o)])  # noqa: E731
        else:
            in_scope = lambda t: _namespace(t) == _namespace(o)  # noqa: E731
        labels = (lambda t: t.get("metadata", {}).get("labels")) if kind == "ServiceMonitor" else _pod_labels
        selected[ident(o)] = {ident(t) for t in pool if in_scope(t) and matches(selector, labels(t))}
    return selected, errors


def check_selectors(chart, recipe, pairs):
    """RCP-10 on pre-normalization objects: same selection on both sides.

    pairs maps chart idents to recipe idents. Returns (idents whose selection
    is equal, [errors]).
    """
    chart_sel, errors = selections(chart)
    recipe_sel, recipe_errors = selections(recipe)
    errors += recipe_errors
    # A workload whose selector selects its own pods on both sides.
    failing = {e.split(":")[0] for e in errors}
    equal = {
        pairs[ident(o)]
        for o in chart
        if o.get("kind") in WORKLOAD_KINDS and ident(o) in pairs
        and ident(o) not in failing and pairs[ident(o)] not in failing
    }
    for chart_id, chart_targets in chart_sel.items():
        recipe_id = pairs.get(chart_id)
        if recipe_id is None:
            continue
        if recipe_id not in recipe_sel:
            errors.append(f"{recipe_id}: no selector, the chart's selects {sorted(chart_targets)}")
            continue
        mapped = {pairs.get(t, t) for t in chart_targets}
        if mapped == recipe_sel[recipe_id]:
            equal.add(recipe_id)
        else:
            errors.append(
                f"{recipe_id}: selects {sorted(recipe_sel[recipe_id])}, the chart's {sorted(mapped)}"
            )
    reverse = {v: k for k, v in pairs.items()}
    for recipe_id in recipe_sel:
        if recipe_id in reverse and reverse[recipe_id] not in chart_sel:
            errors.append(f"{recipe_id}: has a selector the chart's object does not have")
    return equal, errors


# Pairing and diff


def pair(chart, recipe):
    """Pair objects by ident, then webhook configurations by their webhook names.

    Returns (pairs chart->recipe ident, renamed [(chart, recipe)], only chart, only recipe).
    """
    chart_ids = {ident(o): o for o in chart}
    recipe_ids = {ident(o): o for o in recipe}
    pairs = {i: i for i in chart_ids if i in recipe_ids}
    renamed = []
    left = {i: o for i, o in chart_ids.items() if i not in pairs}
    right = {i: o for i, o in recipe_ids.items() if i not in pairs}

    def hooks(o):
        return (o.get("kind"), tuple(sorted(w.get("name", "") for w in o.get("webhooks") or [])))

    for kind in WEBHOOK_KINDS:
        lw = [i for i, o in left.items() if o.get("kind") == kind]
        rw = [i for i, o in right.items() if o.get("kind") == kind]
        for li in lw:
            same = [ri for ri in rw if hooks(right[ri]) == hooks(left[li])]
            if len(same) == 1:
                pairs[li] = same[0]
                renamed.append((li, same[0]))
                rw.remove(same[0])
                del right[same[0]]
        for li, _ in renamed:
            left.pop(li, None)
    return pairs, renamed, sorted(left), sorted(right)


@dataclass
class Difference:
    obj: str
    path: list
    chart: object
    recipe: object
    cls: str = ""

    def where(self):
        out = ""
        for p in self.path:
            out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else p)
        return out

    def __str__(self):
        cls = self.cls or "NOT ACCEPTED"
        fmt = lambda v: v if v is MISSING else json.dumps(v, sort_keys=True)  # noqa: E731
        return f"{cls}: {self.obj} {self.where()}: chart {fmt(self.chart)}, recipe {fmt(self.recipe)}"


def _canon(v):
    return json.dumps(v, sort_keys=True)


def diff(a, b, path=()):
    """Differences between two normalized values; a list that is a
    permutation of the other is one difference at the list."""
    path = list(path)
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for key in sorted(set(a) | set(b)):
            out += diff(a.get(key, MISSING), b.get(key, MISSING), path + [key])
        return out
    if isinstance(a, list) and isinstance(b, list):
        if a == b:
            return []
        if len(a) == len(b) and sorted(map(_canon, a)) == sorted(map(_canon, b)):
            return [(path, a, b)]
        if len(a) != len(b):
            return [(path, a, b)]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff(x, y, path + [i])
        return out
    return [] if a == b else [(path, a, b)]


def _get(obj, path):
    for p in path:
        if isinstance(p, int):
            obj = obj[p] if isinstance(obj, list) and p < len(obj) else None
        else:
            obj = obj.get(p) if isinstance(obj, dict) else None
        if obj is None:
            return None
    return obj


def _container_ports(pod):
    ports = {}
    for c in (pod or {}).get("containers") or []:
        for p in c.get("ports") or []:
            if "name" in p:
                ports[p["name"]] = p["containerPort"]
    return ports


def _resolves(named, number, ports):
    return isinstance(named, str) and isinstance(number, int) and ports.get(named) == number


def classify(d, chart_obj, recipe_obj, ctx):
    """The RCP-12 class of one difference, or "" if it is not accepted."""
    path, kind = d.path, recipe_obj.get("kind")
    last = path[-1] if path else None

    if d.obj in ctx["selection_equal"] and (
        path[:2] == ["spec", "selector"] or path[:2] == ["spec", "podSelector"]
    ):
        return SELECTOR_SCHEME

    if last == "automountServiceAccountToken":
        unset_side = "chart" if d.chart is MISSING else "recipe" if d.recipe is MISSING else None
        value = d.recipe if unset_side == "chart" else d.chart
        if unset_side and value is True and kind == "ServiceAccount":
            return EXPLICIT_DEFAULT
        if unset_side and isinstance(value, bool) and kind != "ServiceAccount":
            obj = chart_obj if unset_side == "chart" else recipe_obj
            pod = _get(obj, path[:-1]) or {}
            sa = ctx[unset_side + "_by_id"].get(
                f"ServiceAccount/{obj['metadata'].get('namespace')}/{pod.get('serviceAccountName', 'default')}"
            )
            # A pod without the field mounts the token unless its ServiceAccount sets false.
            if value is (sa is None or sa.get("automountServiceAccountToken") is not False):
                return EXPLICIT_DEFAULT

    # The generator renders securityContext: {} on a container that sets none, and no lifecycle: {} (RCP-12).
    if last in ("securityContext", "lifecycle") and "containers" in path and {_canon(d.chart), _canon(d.recipe)} == {_canon(MISSING), "{}"}:
        return EXPLICIT_DEFAULT

    # cert-manager 1.18 and later default a Certificate's rotationPolicy to Always.
    if kind == "Certificate" and recipe_obj.get("apiVersion", "").startswith("cert-manager.io/"):
        unset = _canon(MISSING)
        if (path == ["spec", "privateKey", "rotationPolicy"] and {_canon(d.chart), _canon(d.recipe)} == {unset, '"Always"'}) or (
            path == ["spec", "privateKey"] and {_canon(d.chart), _canon(d.recipe)} == {unset, _canon({"rotationPolicy": "Always"})}
        ):
            return EXPLICIT_DEFAULT

    if last in ("targetPort", "port"):
        if kind == "Service" and last == "targetPort":
            for side, value, other in (("chart", d.chart, d.recipe), ("recipe", d.recipe, d.chart)):
                obj_id = d.obj if side == "recipe" else ctx["reverse"].get(d.obj, d.obj)
                for target in ctx[side + "_selected"].get(obj_id, ()):
                    pod = _get(ctx[side + "_by_id"][target], ["spec", "template", "spec"])
                    if _resolves(value, other, _container_ports(pod)):
                        return PORT_BY_NAME
        elif "containers" in path:
            i = path.index("containers")
            for value, other, obj in ((d.chart, d.recipe, chart_obj), (d.recipe, d.chart, recipe_obj)):
                if _resolves(value, other, _container_ports(_get(obj, path[:i]))):
                    return PORT_BY_NAME

    # The generator names a workload's container after the component, sorts
    # container ports by name and names webhook configurations <namespace>-<component>.
    if len(path) == 6 and path[3] == "containers" and path[4] == 0 and last == "name":
        if d.recipe == recipe_obj["metadata"]["name"]:
            return DERIVED_NAME
    if last == "ports" and "containers" in path and isinstance(d.chart, list) and isinstance(d.recipe, list):
        if sorted(map(_canon, d.chart)) == sorted(map(_canon, d.recipe)) and d.recipe == sorted(
            d.recipe, key=lambda p: p.get("name", "")
        ):
            return DERIVED_NAME
    if path == ["metadata", "name"] and kind in WEBHOOK_KINDS:
        services = {((w.get("clientConfig") or {}).get("service") or {}).get("namespace") for w in recipe_obj.get("webhooks") or []}
        if len(services) == 1 and str(d.recipe).startswith(f"{services.pop()}-"):
            return DERIVED_NAME
    return ""


def secret_reads(objs):
    """(namespace, name) -> the keys that the pods of objs read from that Secret, None for every key:
    secretKeyRef and the items of a secret volume name keys, envFrom and a volume without items do not."""
    reads = {}

    def add(namespace, name, keys):
        if name:
            seen = reads.get((namespace, name), set())
            reads[(namespace, name)] = None if keys is None or seen is None else seen | keys

    for o in objs:
        namespace = (o.get("metadata") or {}).get("namespace")
        for _, template in pod_templates(o):
            pod = template.get("spec") or {}
            for container in (pod.get("initContainers") or []) + (pod.get("containers") or []):
                for env in container.get("env") or []:
                    ref = (env.get("valueFrom") or {}).get("secretKeyRef") or {}
                    add(namespace, ref.get("name"), {ref.get("key")})
                for env_from in container.get("envFrom") or []:
                    add(namespace, (env_from.get("secretRef") or {}).get("name"), None)
            for volume in pod.get("volumes") or []:
                secret = volume.get("secret") or {}
                items = secret.get("items")
                add(namespace, secret.get("secretName"), {i.get("key") for i in items} if items else None)
    return reads


def referenced_secrets(chart_raw, only_recipe):
    """RCP-243: the Secrets only in the recipe that pods of the chart side read by name, each with exactly
    the keys those pods read. A chart that names a Secret the user creates, such as through extra
    environment variables, has no object for it, and the recipe renders the Secret."""
    reads = secret_reads(chart_raw)
    out = []
    for o in only_recipe:
        meta = o.get("metadata") or {}
        key = (meta.get("namespace"), meta.get("name"))
        if o.get("kind") != "Secret" or key not in reads:
            continue
        keys = set(o.get("data") or {}) | set(o.get("stringData") or {})
        if reads[key] is None or keys == reads[key]:
            out.append(ident(o))
    return sorted(out)


def compare(chart_raw, recipe_raw):
    """RCP-9, RCP-10 and RCP-12 on the objects outside RBAC.

    chart_raw and recipe_raw are the API server's objects before
    normalization. Returns a dict with the differences, selector errors and
    unpaired objects.
    """
    chart_raw = [o for o in chart_raw if o.get("kind") not in RBAC_KINDS]
    recipe_raw = [o for o in recipe_raw if o.get("kind") not in RBAC_KINDS]
    pairs, renamed, only_chart, only_recipe = pair(chart_raw, recipe_raw)
    referenced = referenced_secrets(chart_raw, [o for o in recipe_raw if ident(o) in only_recipe])
    only_recipe = [i for i in only_recipe if i not in referenced]
    selection_equal, selector_errors = check_selectors(chart_raw, recipe_raw, pairs)
    ctx = {
        "selection_equal": selection_equal,
        "reverse": {v: k for k, v in pairs.items()},
        "chart_by_id": {ident(o): o for o in chart_raw},
        "recipe_by_id": {ident(o): o for o in recipe_raw},
        "chart_selected": selections(chart_raw)[0],
        "recipe_selected": selections(recipe_raw)[0],
    }
    chart_n = {ident(o): normalize(o, "chart") for o in chart_raw}
    recipe_n = {ident(o): normalize(o, "recipe") for o in recipe_raw}
    differences = []
    for chart_id, recipe_id in sorted(pairs.items()):
        for path, a, b in diff(chart_n[chart_id], recipe_n[recipe_id]):
            d = Difference(recipe_id, path, a, b)
            d.cls = classify(d, ctx["chart_by_id"][chart_id], ctx["recipe_by_id"][recipe_id], ctx)
            differences.append(d)
    return {
        "objects": (len(chart_raw), len(recipe_raw)),
        "differences": differences,
        "renamed": renamed,
        "only_chart": only_chart,
        "only_recipe": only_recipe,
        "referenced_secrets": referenced,
        "selector_errors": selector_errors,
        "selection_equal": len(selection_equal),
    }


# RBAC (RCP-11)


def rbac_subjects(objs):
    """Every subject a RoleBinding or ClusterRoleBinding names, as (kind, namespace, name)."""
    out = set()
    for o in objs:
        if o.get("kind") not in ("RoleBinding", "ClusterRoleBinding"):
            continue
        for s in o.get("subjects") or []:
            ns = s.get("namespace", "") if s["kind"] == "ServiceAccount" else ""
            out.add((s["kind"], ns, s["name"]))
    return out


def rbac_namespaces(objs, subjects, namespace):
    """Namespaces with a RoleBinding on either side, plus each ServiceAccount's own. A RoleBinding
    without a namespace binds in the target namespace, where it is applied (RCP-11)."""
    out = {o["metadata"].get("namespace", namespace) for o in objs if o.get("kind") == "RoleBinding"}
    out |= {ns for kind, ns, _ in subjects if kind == "ServiceAccount"}
    return out


def impersonation(subject):
    """kubectl flags that act as the subject."""
    kind, ns, name = subject
    if kind == "ServiceAccount":
        return ["--as", f"system:serviceaccount:{ns}:{name}"]
    if kind == "User":
        return ["--as", name]
    return ["--as", "check-group-member", "--as-group", name]


CAN_I_LINE = re.compile(r"^(\S*)\s*(\[[^\]]*\])\s+(\[[^\]]*\])\s+(\[[^\]]*\])\s*$")


def normalize_can_i(text):
    """kubectl auth can-i --list output as sorted lines with sorted verbs."""
    lines = []
    for line in text.splitlines():
        m = CAN_I_LINE.match(line.strip())
        if not m:
            continue
        resource, urls, names, verbs = m.groups()
        verbs = "[" + " ".join(sorted(verbs[1:-1].split())) + "]"
        lines.append(" ".join(p for p in (resource, urls, names, verbs) if p))
    return sorted(set(lines))


def diff_permissions(chart, recipe, sides=("chart", "recipe")):
    """chart and recipe map a label such as 'Group/x in ns' to normalized lines."""
    out = []
    for key in sorted(set(chart) | set(recipe)):
        a, b = set(chart.get(key, [])), set(recipe.get(key, []))
        out += [f"{key}: only {sides[0]}: {line}" for line in sorted(a - b)]
        out += [f"{key}: only {sides[1]}: {line}" for line in sorted(b - a)]
    return out


def aggregated(objs, role):
    """ClusterRoles that aggregate into a built-in role."""
    label = f"rbac.authorization.k8s.io/aggregate-to-{role}"
    return [
        o
        for o in objs
        if o.get("kind") == "ClusterRole" and (o["metadata"].get("labels") or {}).get(label) == "true"
    ]


def untested_aggregation(objs, tested=("view", "edit", "admin")):
    """aggregate-to-* labels of roles kind does not have, such as OpenShift's cluster-reader."""
    out = set()
    for o in objs:
        if o.get("kind") != "ClusterRole":
            continue
        for label, value in (o["metadata"].get("labels") or {}).items():
            prefix = "rbac.authorization.k8s.io/aggregate-to-"
            if label.startswith(prefix) and value == "true" and label[len(prefix):] not in tested:
                out.add(f"{label} ({o['metadata']['name']})")
    return sorted(out)


# Changes against the base (RCP-21)

# A run of characters an image reference consists of; linear to scan, unlike a full reference pattern.
IMAGE_TOKEN = re.compile(r"[\w./:@-]+")


def images(objs):
    """Every image reference pinned by digest anywhere in objs: containers, image arguments, custom resources."""
    return {t for t in IMAGE_TOKEN.findall(json.dumps(objs, default=str)) if DIGEST.search(t)}


def _repository(ref):
    return re.sub(r":[\w.-]+$", "", ref.partition("@")[0])


def grants(objs, namespace):
    """DEC-346: what each subject a binding names may do, from the RBAC objects alone, as
    {"<subject> in <namespace>" or "<subject> cluster-wide": lines like normalize_can_i's}. A role objs do
    not render is one line with its name. ClusterRoles that aggregate into view, edit and admin grant to
    "users bound to <role>", as RCP-11's test users."""
    cluster_roles = {o["metadata"]["name"]: o for o in objs if o.get("kind") == "ClusterRole"}
    roles = {(o["metadata"].get("namespace", namespace), o["metadata"]["name"]): o for o in objs if o.get("kind") == "Role"}
    granted = {}

    def grant(key, rules):
        verbs = granted.setdefault(key, {})
        for rule in rules:
            names = " ".join(sorted(rule.get("resourceNames") or []))
            targets = [f"{f'{r}.{g}' if g else r} [] [{names}]"
                       for g in rule.get("apiGroups") or [] for r in rule.get("resources") or []]
            for t in targets + [f"[{u}] []" for u in rule.get("nonResourceURLs") or []]:
                verbs.setdefault(t, set()).update(rule.get("verbs") or [])

    def rules_of(role):
        selectors = (role.get("aggregationRule") or {}).get("clusterRoleSelectors") or []
        selected = [o for o in cluster_roles.values()
                    if o is not role and any(matches(s, o["metadata"].get("labels")) for s in selectors)]
        return [r for o in (role, *selected) for r in o.get("rules") or []]

    for b in objs:
        if b.get("kind") not in ("RoleBinding", "ClusterRoleBinding"):
            continue
        ns = b["metadata"].get("namespace", namespace) if b["kind"] == "RoleBinding" else None
        ref = b.get("roleRef") or {}
        role = roles.get((ns, ref.get("name"))) if ref.get("kind") == "Role" else cluster_roles.get(ref.get("name"))
        for s in b.get("subjects") or []:
            sa_ns = s.get("namespace", "") if s.get("kind") == "ServiceAccount" else ""
            key = f"{s.get('kind')} {sa_ns + '/' if sa_ns else ''}{s.get('name')} " + (f"in {ns}" if ns else "cluster-wide")
            if role:
                grant(key, rules_of(role))
            else:
                granted.setdefault(key, {})[f"{ref.get('kind')} {ref.get('name')}, not rendered"] = set()
    for role in ("view", "edit", "admin"):
        grant(f"users bound to {role}", [r for o in aggregated(objs, role) for r in o.get("rules") or []])
    return {key: [f"{t} [{' '.join(sorted(v))}]" if v else t for t, v in lines.items()] for key, lines in granted.items()}


def host_access(objs):
    """Webhooks, hostPath volumes, privileged containers, host namespaces, added capabilities and host ports in objs, one line each."""
    out = set()
    for o in objs:
        i, spec = ident(o), o.get("spec") or {}
        if o.get("kind") in WEBHOOK_KINDS:
            out |= {f"webhook {i} {w.get('name')}" for w in o.get("webhooks") or []}
        if o.get("kind") == "PersistentVolume" and spec.get("hostPath"):
            out.add(f"hostPath volume {i}: {spec['hostPath'].get('path')}")
        pods = [spec] if o.get("kind") == "Pod" else [t["spec"] for _, t in pod_templates(o) if isinstance(t.get("spec"), dict)]
        for pod in pods:
            out |= {f"host namespace {i} {k}" for k in ("hostNetwork", "hostPID", "hostIPC") if pod.get(k)}
            out |= {f"hostPath volume {i} {v.get('name')}: {v['hostPath'].get('path')}"
                    for v in pod.get("volumes") or [] if v.get("hostPath")}
            for c in (pod.get("initContainers") or []) + (pod.get("containers") or []):
                context = c.get("securityContext") or {}
                if context.get("privileged"):
                    out.add(f"privileged container {i} {c.get('name')}")
                out |= {f"capability {i} {c.get('name')}: {cap}" for cap in (context.get("capabilities") or {}).get("add") or []}
                out |= {f"host port {i} {c.get('name')}: {p['hostPort']}/{p.get('protocol', 'TCP')}"
                        for p in c.get("ports") or [] if p.get("hostPort")}
    return out


def changes(old, new, namespace):
    """RCP-21: the images that changed, the permissions each subject gains or loses and the host access
    added between the objects of the old and the new recipe."""
    old_images, new_images = images(old), images(new)
    out = []
    for repo in sorted({_repository(r) for r in old_images ^ new_images}):
        a, b = (", ".join(sorted(r for r in s if _repository(r) == repo)) or "none" for s in (old_images, new_images))
        out.append(f"image: {a} -> {b}")
    out += [f"permissions: {line}"
            for line in diff_permissions(grants(old, namespace), grants(new, namespace), ("old", "new"))]
    return out + [f"added {line}" for line in sorted(host_access(new) - host_access(old))]
