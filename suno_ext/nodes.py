"""ComfyUI nodes for step 1: sign-in, account check and live tool export."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from . import oauth
from .mcp_client import MCPError, shared_client, reset_shared_client

CATEGORY = "Suno"


def _fmt_time(ts: Any) -> str:
    if not ts:
        return "unknown"
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(int(ts)))


def _status_text() -> str:
    st = oauth.status()
    if not st["signed_in"]:
        return "Not signed in to Suno. Set action to 'sign in' and run this node."
    return (
        "Signed in to Suno.\n"
        f"Token valid until: {_fmt_time(st['expires_at'])} (refreshes automatically: "
        f"{'yes' if st['has_refresh_token'] else 'no'})\n"
        f"Credentials file: {st['credentials_file']}"
    )


def _has_working_token() -> bool:
    """True when a saved token exists and is valid (refreshing it if it expired)."""
    try:
        oauth.access_token()
        return True
    except Exception:
        return False


class SunoSignIn:
    """Connect ComfyUI to your Suno account (OAuth in your browser)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "action": (["status", "sign in", "sign in again", "finish with pasted URL", "sign out"],
                           {"default": "sign in",
                            "tooltip": "'sign in' only opens the browser when no working token is saved. "
                                       "'sign in again' always starts a new login."}),
                "open_browser": ("BOOLEAN", {"default": True}),
                "timeout_seconds": ("INT", {"default": 180, "min": 30, "max": 900}),
            },
            "optional": {
                "pasted_callback_url": ("STRING", {"default": "", "multiline": False,
                    "tooltip": "Fallback: if the browser ends on a localhost address that doesn't load, "
                               "paste that full address here and run with action 'finish with pasted URL'."}),
            },
        }

    RETURN_TYPES = ("STRING", "BOOLEAN")
    RETURN_NAMES = ("status", "signed_in")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True
    DESCRIPTION = (
        "Sign in to Suno with your own account. 'sign in' opens Suno's approval page in your "
        "browser only when no working token is saved; the link is also printed in the ComfyUI console."
    )

    @classmethod
    def IS_CHANGED(cls, **_):
        return float("nan")  # always re-run

    def run(self, action: str, open_browser: bool, timeout_seconds: int, pasted_callback_url: str = ""):
        if action == "finish with pasted URL":
            oauth.finish_with_pasted(pasted_callback_url)
            reset_shared_client()
            text = _status_text()
        elif action == "sign out":
            oauth.sign_out()
            reset_shared_client()
            text = "Signed out of Suno. Saved tokens were removed."
        elif action == "sign in" and _has_working_token():
            text = _status_text()
        elif action in ("sign in", "sign in again"):
            attempt = oauth.start_login(open_browser=open_browser)
            attempt.wait(timeout_seconds)
            reset_shared_client()
            text = _status_text()
        else:
            text = _status_text()
        signed_in = oauth.status()["signed_in"]
        return {"ui": {"text": [text]}, "result": (text, signed_in)}


class SunoAccount:
    """Show the signed-in Suno account, credits and plan."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"refresh": ("INT", {"default": 0, "min": 0, "max": 2**31 - 1,
                                              "tooltip": "Change to fetch again."})},
        "optional": {"signed_in": ("BOOLEAN", {"forceInput": True,
                     "tooltip": "Connect from Suno Sign In so this node runs after sign-in."})},
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("summary", "raw_json")
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True
    DESCRIPTION = "Reads your Suno profile and credit balance. Spends no credits."

    def run(self, refresh: int, signed_in: bool | None = None):
        client = shared_client()
        out: dict[str, Any] = {}
        for tool in ("account-me", "account-usage"):
            try:
                out[tool] = client.call_tool(tool)
            except MCPError as exc:
                out[tool] = {"error": str(exc)}
        summary = summarize_account(out)
        if isinstance(out.get("account-usage"), dict) and "error" not in out["account-usage"]:
            from .generate import remember_models
            remember_models(out["account-usage"])
        raw = json.dumps(out, indent=2, ensure_ascii=False)
        return {"ui": {"text": [summary]}, "result": (summary, raw)}


def _find(d: Any, *keys: str) -> Any:
    """Depth-first search for the first matching key (schemas may change)."""
    if isinstance(d, dict):
        for k in keys:
            if k in d and d[k] not in (None, "", [], {}):
                return d[k]
        for v in d.values():
            hit = _find(v, *keys)
            if hit is not None:
                return hit
    elif isinstance(d, list):
        for v in d:
            hit = _find(v, *keys)
            if hit is not None:
                return hit
    return None


def summarize_account(out: dict[str, Any]) -> str:
    me = out.get("account-me") or {}
    usage = out.get("account-usage") or {}
    lines = []
    if "error" in me:
        lines.append(f"Profile: {me['error']}")
    else:
        name = _find(me, "display_name", "handle", "username", "name", "email")
        lines.append(f"Account: {name or 'signed in'}")
    if "error" in usage:
        lines.append(f"Usage: {usage['error']}")
    else:
        credits = _find(usage, "credits_left", "credits", "total_credits_left", "remaining_credits")
        plan = _find(usage, "plan", "plan_name", "subscription", "tier")
        models = _find(usage, "allowed_models", "models", "available_models", "model_labels")
        if isinstance(plan, dict):
            plan = _find(plan, "name", "id", "tier") or plan
        lines.append(f"Credits: {credits if credits is not None else 'unknown'}")
        lines.append(f"Plan: {plan or 'unknown'}")
        if models:
            if isinstance(models, list):
                models = ", ".join(str(m.get("name", m.get("id", m)) if isinstance(m, dict) else m) for m in models)
            lines.append(f"Models: {models}")
    return "\n".join(lines)


class SunoListTools:
    """Export every Suno MCP tool your account can see, with input schemas."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"save_to_output": ("BOOLEAN", {"default": True})},
        "optional": {"signed_in": ("BOOLEAN", {"forceInput": True,
                     "tooltip": "Connect from Suno Sign In so this node runs after sign-in."})},
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("markdown",)
    FUNCTION = "run"
    CATEGORY = CATEGORY
    OUTPUT_NODE = True
    DESCRIPTION = "Lists the live Suno MCP tools and schemas (saved as suno/Suno-MCP-Live-Tools.md). Spends no credits."

    @classmethod
    def IS_CHANGED(cls, **_):
        return float("nan")

    def run(self, save_to_output: bool, signed_in: bool | None = None):
        client = shared_client()
        tools = client.list_tools()
        md = tools_markdown(tools, client.server_info, client.protocol_version)
        note = f"{len(tools)} tools found."
        if save_to_output:
            path = _output_dir() / "suno" / "Suno-MCP-Live-Tools.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(md, encoding="utf-8")
            note += f" Saved to {path}"
        return {"ui": {"text": [note]}, "result": (md,)}


def _output_dir() -> Path:
    try:
        import folder_paths  # type: ignore

        return Path(folder_paths.get_output_directory())
    except Exception:
        return Path.cwd() / "output"


def tools_markdown(tools: list[dict[str, Any]], server_info: dict[str, Any], protocol: str) -> str:
    head = [
        "# Suno MCP live tools",
        "",
        f"Exported {time.strftime('%Y-%m-%d %H:%M')} · server {server_info.get('name', '?')} "
        f"{server_info.get('version', '')} · protocol {protocol} · {len(tools)} tools",
        "",
    ]
    body = []
    for t in sorted(tools, key=lambda x: x.get("name", "")):
        body.append(f"## `{t.get('name')}`")
        if t.get("description"):
            body.append("")
            body.append(t["description"].strip())
        if t.get("annotations"):
            body.append("")
            body.append(f"Annotations: `{json.dumps(t['annotations'])}`")
        body.append("")
        body.append("```json")
        body.append(json.dumps(t.get("inputSchema", {}), indent=2, ensure_ascii=False))
        body.append("```")
        if t.get("outputSchema"):
            body.append("")
            body.append("Output schema:")
            body.append("```json")
            body.append(json.dumps(t["outputSchema"], indent=2, ensure_ascii=False))
            body.append("```")
        body.append("")
    return "\n".join(head + body)


from .generate import NODE_CLASS_MAPPINGS as _GEN_NODES, NODE_DISPLAY_NAME_MAPPINGS as _GEN_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS = {
    "SunoSignIn": SunoSignIn,
    "SunoAccount": SunoAccount,
    "SunoListTools": SunoListTools,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SunoSignIn": "Suno Sign In",
    "SunoAccount": "Suno Account",
    "SunoListTools": "Suno List MCP Tools",
}

NODE_CLASS_MAPPINGS.update(_GEN_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_GEN_NAMES)

from .custom import NODE_CLASS_MAPPINGS as _CUSTOM_NODES, NODE_DISPLAY_NAME_MAPPINGS as _CUSTOM_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_CUSTOM_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_CUSTOM_NAMES)

from .remix import NODE_CLASS_MAPPINGS as _REMIX_NODES, NODE_DISPLAY_NAME_MAPPINGS as _REMIX_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_REMIX_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_REMIX_NAMES)

from .library import NODE_CLASS_MAPPINGS as _LIB_NODES, NODE_DISPLAY_NAME_MAPPINGS as _LIB_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_LIB_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_LIB_NAMES)

from .analysis import NODE_CLASS_MAPPINGS as _AN_NODES, NODE_DISPLAY_NAME_MAPPINGS as _AN_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_AN_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_AN_NAMES)

from .extras import NODE_CLASS_MAPPINGS as _EX_NODES, NODE_DISPLAY_NAME_MAPPINGS as _EX_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_EX_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_EX_NAMES)

from .mozart import NODE_CLASS_MAPPINGS as _MOZART_NODES, NODE_DISPLAY_NAME_MAPPINGS as _MOZART_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_MOZART_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_MOZART_NAMES)

from .mozart_tools import NODE_CLASS_MAPPINGS as _MOZART_TOOLS, NODE_DISPLAY_NAME_MAPPINGS as _MOZART_TOOL_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_MOZART_TOOLS)
NODE_DISPLAY_NAME_MAPPINGS.update(_MOZART_TOOL_NAMES)

from .mozart_upload import NODE_CLASS_MAPPINGS as _MOZART_UP, NODE_DISPLAY_NAME_MAPPINGS as _MOZART_UP_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_MOZART_UP)
NODE_DISPLAY_NAME_MAPPINGS.update(_MOZART_UP_NAMES)

from .mozart_mcp import NODE_CLASS_MAPPINGS as _MOZART_MCP, NODE_DISPLAY_NAME_MAPPINGS as _MOZART_MCP_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_MOZART_MCP)
NODE_DISPLAY_NAME_MAPPINGS.update(_MOZART_MCP_NAMES)

from .ableton import NODE_CLASS_MAPPINGS as _DAW_NODES, NODE_DISPLAY_NAME_MAPPINGS as _DAW_NAMES  # noqa: E402

NODE_CLASS_MAPPINGS.update(_DAW_NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(_DAW_NAMES)
