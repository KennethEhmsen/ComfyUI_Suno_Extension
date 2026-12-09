"""Every node follows ComfyUI's contract: valid INPUT_TYPES, matching RETURN_* lengths, and a
FUNCTION that accepts every input by name (ComfyUI calls it with keyword arguments)."""

import inspect

import pytest

from suno_ext.nodes import NODE_CLASS_MAPPINGS as M, NODE_DISPLAY_NAME_MAPPINGS as N

KNOWN = {"STRING", "INT", "FLOAT", "BOOLEAN", "AUDIO", "IMAGE"}
FOREIGN = {"ROFORMER_STEMS"}  # types from other packs (ComfyUI-Roformer) that our nodes accept


@pytest.mark.parametrize("name", sorted(M))
def test_node_contract(name):
    cls = M[name]
    assert name in N and N[name]
    spec = cls.INPUT_TYPES()
    assert set(spec) <= {"required", "optional", "hidden"}
    fn = getattr(cls(), cls.FUNCTION)
    params = inspect.signature(fn).parameters
    takes_kw = any(p.kind == p.VAR_KEYWORD for p in params.values())
    for group in ("required", "optional"):
        for inp, (typ, *rest) in spec.get(group, {}).items():
            assert isinstance(typ, list) or typ in KNOWN | FOREIGN, f"{name}.{inp}: {typ}"
            if isinstance(typ, list):
                default = (rest[0] if rest else {}).get("default", typ[0])
                assert default in typ, f"{name}.{inp} default {default!r}"
            assert inp in params or takes_kw, f"{name}.{cls.FUNCTION} lacks '{inp}'"
            if group == "optional" and inp in params:
                assert params[inp].default is not inspect.Parameter.empty, f"{name}.{inp} needs a default"
    assert len(cls.RETURN_TYPES) == len(cls.RETURN_NAMES)
    assert all(t in KNOWN for t in cls.RETURN_TYPES), name
    assert cls.CATEGORY.startswith(("Suno", "Mozart", "SongForge"))


def test_display_names_are_unique():
    assert len(set(N.values())) == len(N)
