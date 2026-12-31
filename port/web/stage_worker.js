// Draws rows of the 3D stage off the main thread. Each worker runs its own
// instance of the core; the main thread sends the words from gh_stage_inputs
// and gets the pixels of its rows back.
const W = 960;
let core = null, state = 0, inputs = 0, stage = null, band = null;

async function start(msg) {
  const [module, stageBytes, bandBytes] = await Promise.all(
    ['gh3.wasm', 'data/stage.bin', 'data/band.bin'].map(async (url) => {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`could not fetch ${url}`);
      return res.arrayBuffer();
    }));
  core = (await WebAssembly.instantiate(module, {})).instance.exports;
  core.__wasm_call_ctors?.();
  const alloc = (n) => {
    const p = core.blood_alloc(n, 16) >>> 0;
    if (!p) throw new Error('stage worker out of memory');
    return p;
  };
  const pass = (buf) => {
    const ptr = alloc(buf.byteLength);
    new Uint8Array(core.memory.buffer, ptr, buf.byteLength).set(new Uint8Array(buf));
    return { ptr, len: buf.byteLength };
  };
  state = alloc(core.gh_size());
  core.gh_init(state);
  stage = pass(stageBytes);
  band = pass(bandBytes);
  inputs = alloc(msg.words * 4);
  postMessage({ ready: true });
}

onmessage = async ({ data }) => {
  try {
    if (data.start) {
      await start(data);
      return;
    }
    const { y0, y1 } = data;
    const began = performance.now();
    new Uint32Array(core.memory.buffer, inputs, data.inputs.length).set(data.inputs);
    const ok = core.gh_stage_draw(state, inputs, data.inputs.length, stage.ptr, stage.len,
      band.ptr, band.len, y0, y1) === 1;
    const pixels = new Uint8Array(core.memory.buffer, state + y0 * W * 4, (y1 - y0) * W * 4).slice();
    postMessage({ ok, y0, ms: performance.now() - began, pixels: pixels.buffer }, [pixels.buffer]);
  } catch (err) {
    postMessage({ error: String(err?.message ?? err) });
  }
};
