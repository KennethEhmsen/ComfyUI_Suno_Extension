// Shows the short text that Suno and Mozart nodes report (ui.text) right on the node,
// so results such as a price, a summary or your limits are readable without an extra display node.
import { app } from "../../scripts/app.js";
import { ComfyWidgets } from "../../scripts/widgets.js";

const OURS = /^(Suno|Mozart|SongForge)/;

function showText(node, lines) {
  const text = (Array.isArray(lines) ? lines : [lines]).filter((t) => t != null).join("\n");
  let w = node.widgets?.find((x) => x.name === "result_text");
  if (!w) {
    w = ComfyWidgets.STRING(node, "result_text", ["STRING", { multiline: true }], app).widget;
    w.serialize = false; // display only: never stored in the workflow
    if (w.inputEl) {
      w.inputEl.readOnly = true;
      w.inputEl.style.opacity = 0.85;
    }
  }
  w.value = text;
  node.setDirtyCanvas?.(true, true);
}

app.registerExtension({
  name: "suno.showText",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (!OURS.test(nodeData?.name || "")) return;
    const onExecuted = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (message) {
      onExecuted?.apply(this, arguments);
      if (message?.text?.length) showText(this, message.text);
    };
  },
});
