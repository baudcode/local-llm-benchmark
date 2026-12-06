// Hidden grader: node grade_api.mjs <pkg_dir> [nowasm]. Prints the checks as JSON.
// It tests pkg/rgb_bgr.js. In the mode "nowasm", rgb_bgr.wasm is absent and init() must reject.
import path from "node:path";
import { pathToFileURL } from "node:url";

const memories = [];
const keep = (inst) => {
  for (const v of Object.values(inst.exports)) if (v instanceof WebAssembly.Memory) memories.push(v);
  return inst;
};
const origInstantiate = WebAssembly.instantiate;
WebAssembly.instantiate = async (...a) => {
  const r = await origInstantiate.apply(WebAssembly, a);
  keep(r instanceof WebAssembly.Instance ? r : r.instance);
  return r;
};
if (WebAssembly.instantiateStreaming) {
  const origStreaming = WebAssembly.instantiateStreaming;
  WebAssembly.instantiateStreaming = async (...a) => {
    const r = await origStreaming.apply(WebAssembly, a);
    keep(r.instance);
    return r;
  };
}
const OrigInstance = WebAssembly.Instance;
WebAssembly.Instance = new Proxy(OrigInstance, {
  construct(t, args, nt) { return keep(Reflect.construct(t, args, nt)); },
});

let seed = 1n;
function rng(s) { seed = BigInt(s); }
function byte() {
  seed = (seed * 6364136223846793005n + 1442695040888963407n) & 0xffffffffffffffffn;
  return Number((seed >> 33n) & 0xffn);
}
function bytes(n) { const b = new Uint8Array(n); for (let i = 0; i < n; i++) b[i] = byte(); return b; }
function minLen(w, h, s) { return h === 0 ? 0 : (h - 1) * s + w * 3; }
function expected(src, w, h, s) {
  const out = new Uint8Array(w * h * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let k = 0; k < 3; k++)
    out[(y * w + x) * 3 + k] = src[y * s + x * 3 + (2 - k)];
  return out;
}
const eq = (a, b) => a instanceof Uint8Array && a.length === b.length && a.every((v, i) => v === b[i]);
function errorOf(f) { try { f(); return "no error"; } catch (e) { return String(e && e.message); } }

function contains(hay, needle) {
  outer: for (let i = hay.indexOf(needle[0]); i !== -1 && i <= hay.length - needle.length; i = hay.indexOf(needle[0], i + 1)) {
    for (let j = 1; j < needle.length; j++) if (hay[i + j] !== needle[j]) continue outer;
    return true;
  }
  return false;
}

async function main() {
  const [pkgDir, mode] = process.argv.slice(2);
  const checks = {};
  const notes = [];
  let mod;
  try { mod = await import(pathToFileURL(path.join(pkgDir, "rgb_bgr.js")).href); } catch (e) { return { checks: { js_module: false }, notes: [String(e)] }; }
  checks.js_module = typeof mod.init === "function" && typeof mod.rgbToBgr === "function";
  if (!checks.js_module) return { checks, notes: ["init or rgbToBgr is not exported"] };

  if (mode === "nowasm") {
    let rejected = false;
    try { await Promise.race([mod.init(), new Promise((_, r) => setTimeout(() => r(new Error("timeout")), 5000))]); }
    catch (e) { rejected = true; }
    return { checks: { init_needs_wasm: rejected }, notes };
  }

  try { await mod.init(); checks.init = true; } catch (e) { checks.init = false; notes.push("init: " + e); return { checks, notes }; }
  const conv = mod.rgbToBgr;
  const run = (name, f) => { try { const ok = f(); checks[name] = !!ok; if (!ok) notes.push(name + " failed"); } catch (e) { checks[name] = false; notes.push(name + ": " + e); } };

  run("js_swap", () => {
    if (!eq(conv(new Uint8Array([1, 2, 3]), 1, 1, 3), new Uint8Array([3, 2, 1]))) return false;
    let i = 0;
    for (const [w, h] of [[1, 1], [7, 3], [64, 1], [640, 480]]) {
      rng(100 + i++); const src = bytes(minLen(w, h, w * 3));
      if (!eq(conv(src, w, h, w * 3), expected(src, w, h, w * 3))) { notes.push(`swap ${w}x${h}`); return false; }
    }
    return eq(conv(new Uint8Array(0), 0, 0, 0), new Uint8Array(0)) && conv(new Uint8Array(0), 5, 0, 15).length === 0;
  });
  run("js_stride", () => {
    const known = new Uint8Array([1, 2, 3, 4, 5, 6, 0xee, 0xee, 7, 8, 9, 10, 11, 12]);
    const kept = conv(known, 2, 2, 8);
    const keptWant = new Uint8Array([3, 2, 1, 6, 5, 4, 9, 8, 7, 12, 11, 10]);
    if (!eq(kept, keptWant)) return false;
    let i = 0;
    for (const [w, h, s, extra] of [[7, 3, 22, 0], [13, 11, 64, 0], [5, 4, 20, 0], [4, 3, 17, 5], [320, 240, 964, 0]]) {
      rng(200 + i++); const src = bytes(minLen(w, h, s) + extra); const copy = src.slice();
      if (!eq(conv(src, w, h, s), expected(src, w, h, s)) || !eq(src, copy)) { notes.push(`stride ${w}x${h}/${s}`); return false; }
    }
    // A result must stay valid after later calls.
    if (!eq(kept, keptWant)) { notes.push("an earlier result changed after later calls"); return false; }
    return true;
  });
  run("js_errors", () => {
    const got = [
      errorOf(() => conv(new Uint8Array(100), 4, 2, 11)),
      errorOf(() => conv(new Uint8Array(2), 4, 2, 11)),
      errorOf(() => conv(new Uint8Array(minLen(5, 4, 20) - 1), 5, 4, 20)),
      errorOf(() => conv(new Uint8Array(2), 1, 1, 3)),
    ];
    const want = ["StrideTooSmall", "StrideTooSmall", "BufferTooShort", "BufferTooShort"];
    if (got.some((g, i) => g !== want[i])) { notes.push("errors: " + JSON.stringify(got)); return false; }
    // The module must still work after an error.
    return eq(conv(new Uint8Array([9, 8, 7]), 1, 1, 3), new Uint8Array([7, 8, 9]));
  });
  run("uses_wasm_memory", () => {
    rng(900); const src = bytes(3 * 4096); const out = conv(src, 4096, 1, 3 * 4096);
    if (!eq(out, expected(src, 4096, 1, 3 * 4096))) return false;
    if (memories.length === 0) { notes.push("no WebAssembly.Memory was instantiated"); return false; }
    return memories.some((m) => contains(new Uint8Array(m.buffer), out));
  });
  return { checks, notes };
}

main().then(
  (r) => { console.log(JSON.stringify(r)); process.exit(0); },
  (e) => { console.log(JSON.stringify({ checks: { js_module: false }, notes: [String(e)] })); process.exit(0); },
);
setTimeout(() => {
  console.log(JSON.stringify({ checks: {}, notes: ["the module did not finish in 60 s"] }));
  process.exit(0);
}, 60000).unref();
