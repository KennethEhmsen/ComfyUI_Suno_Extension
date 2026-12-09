// Some other node packs fill every widget named "lyrics" with their own placeholder (for example
// "custom") when a node is created or loaded. On SongForge nodes that wipes your lyrics, so put
// back the value the workflow saved (or the node's default) when that happens.
import { app } from "../../scripts/app.js";

const OURS = /^(Suno|Mozart)/;
const FOREIGN = new Set(["custom", "<select a prompt>"]);

function guard(node, wanted) {
  // The latest wish wins: a node that is created and then loaded keeps the saved value.
  node.__songforgeLyrics = wanted;
  const fix = () => {
    for (const [name, value] of Object.entries(node.__songforgeLyrics || {})) {
      const w = node.widgets?.find((x) => x.name === name);
      if (w && FOREIGN.has(w.value) && !FOREIGN.has(value)) {
        w.value = value;
        w.callback?.(value);
        node.setDirtyCanvas?.(true, true);
      }
    }
  };
  // Other extensions run in the same tick or a little later.
  for (const ms of [0, 50, 300, 1000]) setTimeout(fix, ms);
}

app.registerExtension({
  name: "songforge.lyricsGuard",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (!OURS.test(nodeData?.name || "")) return;
    const spec = { ...(nodeData.input?.required || {}), ...(nodeData.input?.optional || {}) };
    const defaults = {};
    for (const [name, def] of Object.entries(spec)) {
      if (name.includes("lyrics") && def?.[0] === "STRING" && !def?.[1]?.forceInput) {
        defaults[name] = def?.[1]?.default ?? "";
      }
    }
    if (!Object.keys(defaults).length) return;

    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const r = onNodeCreated?.apply(this, arguments);
      guard(this, defaults);
      return r;
    };
    const onConfigure = nodeType.prototype.onConfigure;
    nodeType.prototype.onConfigure = function (info) {
      const r = onConfigure?.apply(this, arguments);
      const saved = {};
      const values = info?.widgets_values;
      if (Array.isArray(values)) {
        const names = (this.widgets || []).map((w) => w.name);
        for (const name of Object.keys(defaults)) {
          const i = names.indexOf(name);
          if (i >= 0 && typeof values[i] === "string") saved[name] = values[i];
        }
      }
      guard(this, { ...defaults, ...saved });
      return r;
    };
  },
});
