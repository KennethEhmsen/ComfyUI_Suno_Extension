// Send to Ableton is meant for the free local stems of the ComfyUI-Roformer pack. When someone adds the
// node (or opens a workflow with it) and that pack isn't installed, say once how to get it.
import { app } from "../../scripts/app.js";

const PACK_URL = "https://registry.comfy.org/nodes/comfyui-roformer";
let warned = false;

function roformerInstalled() {
  const types = globalThis.LiteGraph?.registered_node_types || {};
  return "RoformerSeparate" in types;
}

function warn() {
  if (warned || roformerInstalled()) return;
  warned = true;
  const detail = "Send to Ableton splits stems for free with the ComfyUI-Roformer pack, which isn't installed. " +
    "Install it from Manager → Custom Nodes Manager → search \"ComfyUI-Roformer\" (or " + PACK_URL +
    "), then restart ComfyUI. Without it you can still connect any AUDIO stems.";
  const toast = app.extensionManager?.toast;
  if (toast?.add) {
    toast.add({ severity: "warn", summary: "ComfyUI-Roformer not installed", detail, life: 15000 });
  } else {
    console.warn("[SongForge] " + detail);
  }
}

app.registerExtension({
  name: "songforge.roformerCheck",
  nodeCreated(node) {
    if (node?.comfyClass === "SongForgeSendToAbleton") setTimeout(warn, 500);
  },
});
