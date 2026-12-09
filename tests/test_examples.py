"""Every example workflow lines up with the nodes' current INPUT_TYPES, as ComfyUI's frontend reads it."""

import json
from pathlib import Path

import pytest

from suno_ext.nodes import NODE_CLASS_MAPPINGS as M

FOLDER = Path(__file__).parent.parent / "example_workflows"
EXAMPLES = sorted(FOLDER.glob("*.json"))


def test_examples_found():
    assert len(EXAMPLES) >= 17
    assert all(p.name.startswith(("suno-", "mozart-")) for p in EXAMPLES), "name examples suno-* or mozart-*"
    # ComfyUI's template browser shows <name>.jpg as the thumbnail.
    assert all(p.with_suffix(".jpg").exists() for p in EXAMPLES), "run tools/make_thumbnails (see docs/examples.md)"


def widget_specs(cls):
    out = []
    for group in ("required", "optional"):
        for name, (typ, *rest) in cls.INPUT_TYPES().get(group, {}).items():
            opts = rest[0] if rest else {}
            if opts.get("forceInput"):
                continue
            out.append((name, typ, opts))
            if opts.get("control_after_generate"):
                out.append((name + "__control", ["fixed", "increment", "decrement", "randomize"], {}))
    return out


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_example_matches_nodes(path):
    wf = json.loads(path.read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in wf["nodes"]}
    for n in wf["nodes"]:
        assert n["type"] in M, f"{path.name}: unknown node {n['type']}"
        specs = widget_specs(M[n["type"]])
        values = n["widgets_values"]
        assert len(values) == len(specs), f"{path.name} node {n['id']} {n['type']}"
        for (name, typ, opts), v in zip(specs, values):
            if isinstance(typ, list):
                assert v in typ, f"{n['type']}.{name}={v!r}"
            elif typ == "INT":
                assert isinstance(v, int) and opts.get("min", v) <= v <= opts.get("max", v), f"{n['type']}.{name}"
            elif typ == "FLOAT":
                assert isinstance(v, (int, float)) and opts.get("min", v) <= v <= opts.get("max", v)
            elif typ == "BOOLEAN":
                assert isinstance(v, bool)
            elif typ == "STRING":
                assert isinstance(v, str)
    for lid, src, si, dst, di, typ in wf["links"]:
        out_t = M[nodes[src]["type"]].RETURN_TYPES[si]
        in_name = nodes[dst]["inputs"][di]["name"]
        spec = {**M[nodes[dst]["type"]].INPUT_TYPES().get("required", {}),
                **M[nodes[dst]["type"]].INPUT_TYPES().get("optional", {})}
        assert typ == out_t == spec[in_name][0], f"{path.name} link {lid}"


APPS = [p for p in EXAMPLES if "-app-" in p.name]


def test_apps_found():
    assert len(APPS) >= 15


@pytest.mark.parametrize("path", APPS, ids=lambda p: p.name)
def test_app_mode_settings(path):
    """App Mode reads extra.linearMode and extra.linearData ([node_id, widget, {description}] + output node ids)."""
    wf = json.loads(path.read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in wf["nodes"]}
    extra = wf["extra"]
    assert extra["linearMode"] is True
    inputs, outputs = extra["linearData"]["inputs"], extra["linearData"]["outputs"]
    assert inputs and outputs
    for nid, widget, *rest in inputs:
        assert widget in [name for name, _t, _o in widget_specs(M[nodes[nid]["type"]])], f"{path.name}: {widget}"
        assert not rest or set(rest[0]) <= {"description", "height"}
    assert len({(i[0], i[1]) for i in inputs}) == len(inputs), "a widget is listed twice"
    for nid in outputs:
        assert getattr(M[nodes[nid]["type"]], "OUTPUT_NODE", False), f"{path.name}: node {nid} shows nothing"
    # Paid apps start as a dry run, so the first Run only shows the price.
    for n in wf["nodes"]:
        specs = [s[0] for s in widget_specs(M[n["type"]])]
        if "dry_run" in specs and "run_number" in specs:
            assert n["widgets_values"][specs.index("dry_run")] is True, f"{path.name}: {n['type']}"
