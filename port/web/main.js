// The browser host: native/main.c, host.c and the game side of audio.c.
// ?song=<index or id>&diff=0..3&bot=1. window.__gh is for inspection.
const W = 960, H = 540, SR = 44100, IN_BOT = 0x80000000;
const B = (n) => 1 << n;
const [STRUM_DOWN, STRUM_UP, STAR, PAUSE, UP, DOWN, LEFT, RIGHT, ACCEPT, BACK] = [5, 6, 7, 8, 9, 10, 11, 12, 13, 14];
const KEYS = {
  KeyA: B(0), KeyS: B(1), KeyD: B(2), KeyF: B(3), KeyG: B(4),
  Space: B(STRUM_DOWN), ShiftLeft: B(STRUM_UP), ShiftRight: B(STRUM_UP), KeyX: B(STAR),
  Escape: B(PAUSE) | B(BACK), ArrowUp: B(UP), ArrowDown: B(DOWN), ArrowLeft: B(LEFT),
  ArrowRight: B(RIGHT), Enter: B(ACCEPT),
  // Quickplay setlist tabs: Tab = pad_option (BONUS), Backspace = pad_option2 (SETLIST).
  Tab: B(15), Backspace: B(16),
};
// Player 2 keyboard (co-op): H J K L ; frets, N/M strum, P star; I/K/J/L/U/O menus.
const KEYS2 = {
  KeyH: B(0), KeyJ: B(1) | B(LEFT), KeyK: B(2) | B(DOWN), KeyL: B(3) | B(RIGHT),
  Semicolon: B(4), KeyN: B(STRUM_DOWN), KeyM: B(STRUM_UP), KeyP: B(STAR),
  KeyI: B(UP), KeyU: B(ACCEPT), KeyO: B(BACK),
};
// Standard pad layout: [button, bits, bits only outside a song]. See native/host.c.
// Input bit 27 (qb.blood INPUT_GUITAR) marks a pad whose id says Guitar.
const PAD = [
  [0, B(0), B(ACCEPT)], [1, B(1), B(BACK)], [2, B(2), 0], [3, B(3), 0], [4, B(4), 0],
  [5, B(STRUM_DOWN), 0], [13, B(STRUM_DOWN) | B(DOWN), 0], [12, B(STRUM_UP) | B(UP), 0],
  [14, B(LEFT), 0], [15, B(RIGHT), 0], [8, B(STAR), 0], [11, B(STAR), 0], [9, B(PAUSE), 0],
];
const IN_GUITAR = B(27);
const PAD_DEADZONE = 0.12;

const canvas = document.getElementById('game');
const status = document.getElementById('status');
const screen = canvas.getContext('2d');
const image = screen.createImageData(W, H);
const params = new URLSearchParams(location.search);

let wasm, game, charts, art, stage, band, qb, ctx, mixer;
let songNames = [], sfxNames = [], menuNames = [], movieNames = [];
// Matches the VM's 2048-tag store; a full store (some tags are strings)
// needs more than the old 64 KiB scratch buffer.
const SAVE_KEY = 'gh3-save', SAVE_CAP = 1 << 20;
let savePtr = 0, pendingSave = null;
let menuOn = false, menuLoading = false, menuSerial = 0, lastMenuTrack = -1, lastMenuGain = -1;
const frameCanvas = document.createElement('canvas');
frameCanvas.width = W; frameCanvas.height = H;
const frameCtx = frameCanvas.getContext('2d');

// The fullscreen movie: GH3M (MJPEG frames) decoded with createImageBitmap and
// drawn over the frame; audio is decoded and sent to the mixer. native/movie.c
// and native/audio.c do the same with stb_image and stb_vorbis.
const movie = {
  active: false, index: -1, serial: -1, audioSerial: -1,
  data: null, offsets: null, frames: 0, fpsNum: 1, fpsDen: 1,
  frameIdx: -1, loadingFrame: -2, bitmap: null, syncKey: '',
};

// ---- input ----

const held = new Set(), held2 = new Set();
let tapped = 0, tapped2 = 0; // pressed since the last frame, however briefly

function isGameKey(code) { return code in KEYS || code in KEYS2; }
addEventListener('keydown', (e) => {
  wake();
  if (!isGameKey(e.code) || e.metaKey || e.ctrlKey || e.altKey) return;
  e.preventDefault();
  if (e.code in KEYS) {
    held.add(e.code);
    if (!e.repeat) tapped |= KEYS[e.code];
  }
  if (e.code in KEYS2) {
    held2.add(e.code);
    if (!e.repeat) tapped2 |= KEYS2[e.code];
  }
});
addEventListener('keyup', (e) => { held.delete(e.code); held2.delete(e.code); });
addEventListener('blur', () => { held.clear(); held2.clear(); });
addEventListener('pointerdown', wake);

function wake() {
  if (ctx && ctx.state !== 'running') ctx.resume();
}

function padRead(pad, phase) {
  let bits = 0, whammy = 0, tilt = 0;
  if (!pad) return { bits, whammy, tilt };
  for (const [i, always, menu] of PAD)
    if (pad.buttons[i]?.pressed) bits |= always | (phase === 2 ? 0 : menu);
  if ((pad.id ?? '').toLowerCase().includes('guitar')) bits |= IN_GUITAR;
  // Whammy: right stick X either direction, or either trigger (axes[2],
  // buttons[6]/[7]); tilt: right stick Y pushed up (axes[3] negative).
  const bend = Math.max(Math.abs(pad.axes[2] ?? 0), pad.buttons[6]?.value ?? 0,
    pad.buttons[7]?.value ?? 0);
  whammy = Math.min(1000, Math.max(0, Math.round((bend - PAD_DEADZONE) / (1 - PAD_DEADZONE) * 1000)));
  const up = -(pad.axes[3] ?? 0);
  tilt = Math.min(1000, Math.max(0, Math.round((up - PAD_DEADZONE) / (1 - PAD_DEADZONE) * 1000)));
  return { bits, whammy, tilt };
}

function input(phase) {
  let bits = tapped, bits2 = tapped2, whammy = 0, tilt = 0, whammy2 = 0, tilt2 = 0;
  tapped = 0; tapped2 = 0;
  for (const code of held) bits |= KEYS[code];
  for (const code of held2) bits2 |= KEYS2[code];
  // Space (strum down on a keyboard) accepts in the menu only, before the
  // pad adds strum down with its d-pad down.
  if (phase === 0 && (bits & B(STRUM_DOWN)) !== 0) bits |= B(ACCEPT);
  const arrowDown = (bits & B(DOWN)) !== 0; // taken before the pad: its d-pad strums
  const arrowDown2 = (bits2 & B(DOWN)) !== 0;
  // Standard-mapped pads first. PS2-style USB adapters often report mapping ""
  // with the standard layout; fall back to connected pads that have four axes
  // and sixteen buttons (a documented assumption - docs/OPTIONS.md).
  const pads = [...navigator.getGamepads()].filter((p) => p && p.connected);
  const std = pads.filter((p) => p.mapping === 'standard');
  const loose = pads.filter((p) => p.mapping !== 'standard' && p.axes.length >= 4 && p.buttons.length >= 16);
  const list = std.concat(loose);
  const r1 = padRead(list[0], phase);
  bits |= r1.bits; whammy = r1.whammy; tilt = r1.tilt;
  const r2 = padRead(list[1], phase);
  bits2 |= r2.bits; whammy2 = r2.whammy; tilt2 = r2.tilt;
  if (phase === 2 && arrowDown) whammy = 1000;
  if (phase === 2 && arrowDown2) whammy2 = 1000;
  return { bits, whammy, tilt, bits2, whammy2, tilt2 };
}

// ---- audio ----

const send = (message, transfer) => mixer.port.postMessage(message, transfer ?? []);

async function decode(path) {
  try {
    const response = await fetch(path);
    if (!response.ok) return null;
    const buffer = await ctx.decodeAudioData(await response.arrayBuffer());
    const left = buffer.getChannelData(0).slice();
    const right = buffer.getChannelData(buffer.numberOfChannels > 1 ? 1 : 0).slice();
    return [left, right];
  } catch (err) {
    console.warn('no sound from', path, err);
    return null;
  }
}

const buffersOf = (clips) => clips.filter(Boolean).flatMap((c) => c.map((a) => a.buffer));

let loaded = -1, loading = -1, readied = false;

function load(song, coop) {
  const key = song * 2 + (coop ? 1 : 0);
  if (loaded === key) {
    loading = key; // drop a load of another song that is still on the way
    return true;
  }
  if (loading !== key) {
    loading = key;
    const name = songNames[song] + (coop ? '_coop' : '');
    Promise.all(['guitar', 'song', 'rhythm'].map((s) => decode(`data/audio/${name}_${s}.ogg`))).then((stems) => {
      if (loading !== key) return;
      send({ type: 'stems', stems }, buffersOf(stems));
      loaded = key;
    });
  }
  return false;
}

let previewWanted = -1;

function preview(song) {
  if (song === previewWanted) return;
  previewWanted = song;
  send({ type: 'stopPreview' });
  if (song < 0 || !songNames[song]) return;
  decode(`data/audio/${songNames[song]}_preview.ogg`).then((clip) => {
    if (clip && previewWanted === song) send({ type: 'preview', clip }, buffersOf([clip]));
  });
}

// The song clock, in frames. The mixer starts at a known context time, so the
// position is known without asking it; between steps of currentTime follow real
// time and lean towards where the position is due, never going back.
const clock = { running: false, base: 0, start: 0, shown: 0, shownAt: 0, following: false };

function rewind(posMs) {
  const pos = Math.round(posMs * SR / 1000);
  Object.assign(clock, { running: false, shown: pos, following: false });
  send({ type: 'rewind', pos });
}

function run(on) {
  if (on === clock.running) return;
  clock.running = on;
  clock.following = false;
  if (!on) return send({ type: 'pause' });
  const at = Math.round((ctx.currentTime + 0.02) * SR);
  clock.base = Math.round(clock.shown);
  clock.start = at / SR;
  send({ type: 'play', pos: clock.base, at });
}

function clockMs(now) {
  const rate = SR / 1000;
  if (clock.running) {
    const since = ctx.currentTime - clock.start - (ctx.outputLatency || ctx.baseLatency || 0);
    const due = clock.base + Math.max(0, since) * SR;
    let next = clock.shown + (now - clock.shownAt) * rate;
    const off = due - next;
    if (since <= 0) next = clock.shown;
    else if (!clock.following || Math.abs(off) > 40 * rate) next = Math.max(due, clock.shown);
    else next = Math.max(next + off * 0.05, clock.shown);
    clock.shown = next;
    clock.following = since > 0;
  }
  clock.shownAt = now;
  return Math.floor(clock.shown / rate);
}

let lastGains = '';

// Start, stop and load the sound as the game asks. native/main.c: sync_audio().
function sync() {
  const e = wasm, stat = (id) => e.gh_stat(game, id);
  const phase = stat(0), song = stat(1), startPos = stat(41);
  const coop = stat(32) === 1;
  const audioKey = song * 2 + (coop ? 1 : 0);
  preview(stat(16) - 1);
  if (phase !== 1) readied = false;
  else if (!readied) {
    run(false);
    if (load(song, coop)) {
      rewind(stat(41));
      e.gh_audio_ready(game);
      readied = true;
    }
  }
  const gains = [stat(9) / 1000, stat(10) / 1000, stat(11) / 1000];
  const pitch = stat(12) > 0 ? stat(12) / 1000 : 1;
  const stereo = stat(18) === 1;
  const previewGain = Math.max(0, stat(25)) / 1000;
  const key = `${gains} ${pitch} ${stereo} ${previewGain}`;
  if (key !== lastGains) {
    lastGains = key;
    send({ type: 'gains', gains, pitch, stereo, previewGain });
  }
  const wantMenuOn = stat(19) === 1;
  const menuGain = Math.max(0, stat(20)) / 1000;
  if (wantMenuOn !== menuOn) {
    menuOn = wantMenuOn;
    if (!menuOn) { menuSerial++; menuLoading = false; }
    send({ type: 'menuOn', on: menuOn, gain: menuGain });
    lastMenuGain = menuGain;
    if (menuOn) requestMenuTrack();
  } else if (menuOn && menuGain !== lastMenuGain) {
    lastMenuGain = menuGain;
    send({ type: 'menuGain', gain: menuGain });
  }
  run(stat(2) === 1 && loaded === audioKey && ctx.state === 'running');
  const n = e.gh_sfx_count(game) >>> 0;
  for (let i = 0; i < n; i++) send({ type: 'sfx', id: e.gh_sfx_id(game, i) >>> 0, gain: e.gh_sfx_gain(game, i) / 1000 });
  e.gh_sfx_drain(game, n);
}

// ---- persistence (docs/PERSISTENCE.md) ----

function bytesToB64(bytes) {
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000)
    s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

function b64ToBytes(text) {
  const bin = atob(text);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function loadStoredSave() {
  try {
    const s = localStorage.getItem(SAVE_KEY);
    return s ? b64ToBytes(s) : null;
  } catch (err) { return null; }
}

function serializeSave() {
  const sz = wasm.gh_save_size(game) >>> 0;
  if (!sz || sz > SAVE_CAP) return null;
  const n = wasm.gh_save_write(game, qb.ptr, qb.len, savePtr, SAVE_CAP) >>> 0;
  if (!n) return null;
  return new Uint8Array(wasm.memory.buffer, savePtr, n).slice();
}

function saveNow() {
  const bytes = serializeSave();
  if (!bytes) return false;
  try { localStorage.setItem(SAVE_KEY, bytesToB64(bytes)); return true; }
  catch (err) { console.warn('save failed', err); return false; }
}

function tryRestore(data) {
  if (!data || !data.length || data.length > SAVE_CAP) return 1;
  new Uint8Array(wasm.memory.buffer, savePtr, data.length).set(data);
  return wasm.gh_save_restore(game, qb.ptr, qb.len, savePtr, data.length) >>> 0;
}

// Called after sync() every frame. Returns 0/1/2 from gh_save_restore while a
// boot save is waiting for the menu VM to be built.
function syncSave() {
  if (pendingSave) {
    const rc = tryRestore(pendingSave);
    if (rc !== 2) pendingSave = null;
  }
  // gh_save_request/gh_load_request rise during the SAVING.../LOADING...
  // dialog screen; the ack is recorded while the dialog keeps that screen up
  // for its display time (docs/PERSISTENCE.md).
  if (wasm.gh_save_request(game) >>> 0) wasm.gh_save_ack(game, saveNow() ? 1 : 0);
  if (wasm.gh_load_request(game) >>> 0) {
    const data = loadStoredSave();
    const ok = data && tryRestore(data) === 0 ? 1 : 0;
    wasm.gh_load_ack(game, ok);
  }
}

// ---- menu music ----

function requestMenuTrack() {
  if (!menuOn || menuLoading || !menuNames.length) return;
  menuLoading = true;
  const serial = ++menuSerial;
  let idx = Math.floor(Math.random() * menuNames.length);
  if (menuNames.length > 1 && idx === lastMenuTrack) idx = (idx + 1) % menuNames.length;
  lastMenuTrack = idx;
  const name = menuNames[idx];
  (async () => {
    try {
      const res = await fetch(`data/menu/${name}.ogg`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const raw = await res.arrayBuffer();
      const OC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      const off = new OC(2, 22050, 22050);
      const ab = await off.decodeAudioData(raw);
      const left = ab.getChannelData(0).slice();
      const right = ab.getChannelData(ab.numberOfChannels > 1 ? 1 : 0).slice();
      if (serial === menuSerial && menuOn)
        send({ type: 'menuClip', clip: [left, right], rate: ab.sampleRate }, [left.buffer, right.buffer]);
    } catch (err) {
      console.warn('no menu music', name, err);
    } finally {
      if (serial === menuSerial) menuLoading = false;
    }
  })();
}

// ---- movies ----

function decodeMovieFrame(f, serial) {
  if (!movie.data || f < 0 || f >= movie.frames) return;
  movie.loadingFrame = f;
  const off0 = movie.offsets[f], off1 = movie.offsets[f + 1];
  if (!(off1 > off0) || off1 > movie.data.length) { movie.loadingFrame = -2; movie.frameIdx = f; return; }
  const blob = new Blob([movie.data.subarray(off0, off1)], { type: 'image/jpeg' });
  const done = (bmp) => {
    if (movie.serial !== serial) { bmp?.close?.(); return; }
    if (movie.bitmap && movie.bitmap !== bmp) movie.bitmap.close?.();
    movie.bitmap = bmp;
    movie.frameIdx = f;
    movie.loadingFrame = -2;
  };
  const fail = (err) => {
    if (movie.serial === serial) { movie.loadingFrame = -2; movie.frameIdx = f; }
    console.warn('movie frame decode failed', err);
  };
  if (typeof createImageBitmap === 'function') createImageBitmap(blob).then(done, fail);
  else {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => { URL.revokeObjectURL(url); done(img); };
    img.onerror = (e) => { URL.revokeObjectURL(url); fail(e); };
    img.src = url;
  }
}

function loadMovieVideo(index, serial) {
  const name = movieNames[index];
  if (!name) return;
  fetch(`data/movies/${name}.ghm`).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.arrayBuffer();
  }).then((buf) => {
    if (movie.serial !== serial || movie.index !== index) return;
    const dv = new DataView(buf);
    const magic = String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3));
    const frames = dv.getUint32(12, true);
    if (magic !== 'GH3M' || !frames || dv.getUint32(20, true) !== 24) throw new Error('bad GH3M');
    const offsets = new Uint32Array(frames + 1);
    for (let i = 0; i <= frames; i++) {
      offsets[i] = dv.getUint32(24 + i * 4, true);
      if (offsets[i] > buf.byteLength || (i && offsets[i] < offsets[i - 1])) throw new Error('bad movie index');
    }
    movie.data = new Uint8Array(buf);
    movie.offsets = offsets;
    movie.frames = frames;
    movie.fpsNum = dv.getUint16(8, true) || 1;
    movie.fpsDen = dv.getUint16(10, true) || 1;
  }).catch((err) => console.warn('no movie video', name, err));
}

function requestMovieAudio(index, serial) {
  if (movie.audioSerial === serial) return;
  movie.audioSerial = serial;
  const name = movieNames[index];
  if (!name) return;
  fetch(`data/movies/${name}.ogg`).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.arrayBuffer();
  }).then((buf) => ctx.decodeAudioData(buf)).then((ab) => {
    if (movie.serial !== serial) return;
    const left = ab.getChannelData(0).slice();
    const right = ab.getChannelData(ab.numberOfChannels > 1 ? 1 : 0).slice();
    send({ type: 'movieClip', clip: [left, right], rate: ab.sampleRate, serial });
  }).catch((err) => console.warn('no movie audio', name, err));
}

function syncMovie() {
  const stat = (id) => wasm.gh_stat(game, id);
  const active = (stat(27) >>> 0) === 1;
  const index = stat(28) | 0, timeMs = stat(29) | 0, serial = stat(31) | 0, paused = stat(30) !== 0;
  const key = `${active}|${paused}|${serial}|${index}`;
  if (active || key !== movie.syncKey)
    send({ type: 'movieSync', active, paused, timeMs, serial, index });
  movie.syncKey = key;
  movie.active = active;
  if (!active) return;
  if (movie.serial !== serial || movie.index !== index) {
    movie.serial = serial;
    movie.index = index;
    movie.data = null;
    movie.offsets = null;
    movie.frames = 0;
    movie.frameIdx = -1;
    movie.loadingFrame = -2;
    if (movie.bitmap) movie.bitmap.close?.();
    movie.bitmap = null;
    movie.audioSerial = -1;
    requestMovieAudio(index, serial);
    loadMovieVideo(index, serial);
  }
  if (movie.data && movie.frames > 0) {
    const f = Math.min(movie.frames - 1,
      Math.max(0, Math.floor(timeMs * movie.fpsNum / (1000 * movie.fpsDen))));
    if (f !== movie.frameIdx && f !== movie.loadingFrame) decodeMovieFrame(f, serial);
  }
}

// ---- main ----

const perf = { tick: [], frame: [], clockError: [], previewSwitch: [] };
let last = 0, lastSongMs = 0, wasRunning = 0, lastPreview = 0;

function note(list, value) {
  list.push(value);
  if (list.length > 2000) list.shift();
}

// ---- stage threads ----
// The 3D stage of a song is drawn by workers (stage_worker.js), one frame
// behind, as native/stage_threads.h does. ?threads=0 turns them off.

const STAGE_WORKERS = 3, STAGE_WORDS = 24;
const st = { on: false, workers: [], edges: [], pending: 0, asked: false, inputs: null, have: false, song: 0,
  picture: null, inputsPtr: 0 };

function stageStart() {
  if (params.get('threads') === '0' || (navigator.hardwareConcurrency ?? 1) < 4) return;
  st.inputsPtr = wasm.blood_alloc(STAGE_WORDS * 4, 16) >>> 0;
  st.picture = new Uint8Array(W * H * 4);
  for (let i = 0; i <= STAGE_WORKERS; i++) st.edges.push(Math.floor(H * i / STAGE_WORKERS));
  let ready = 0;
  const fail = (why) => {
    console.warn('stage threads off:', why);
    st.on = false;
    for (const w of st.workers) w.thread.terminate();
  };
  for (let i = 0; i < STAGE_WORKERS; i++) {
    const w = { thread: new Worker('stage_worker.js'), ms: 0, ok: false, y0: 0, y1: 0 };
    w.thread.onerror = (e) => fail(e.message);
    w.thread.onmessage = ({ data }) => {
      if (data.error) return fail(data.error);
      if (data.ready) {
        if (++ready === STAGE_WORKERS) st.on = true;
        return;
      }
      w.ok = data.ok;
      w.ms = data.ms;
      st.picture.set(new Uint8Array(data.pixels), data.y0 * W * 4);
      st.pending--;
    };
    w.thread.postMessage({ start: true, words: STAGE_WORDS });
    st.workers.push(w);
  }
}

// The words of the stage picture the last tick wanted, or null.
function stageInputs() {
  if (!wasm.gh_stage_inputs(game, st.inputsPtr, STAGE_WORDS)) return null;
  return new Uint32Array(wasm.memory.buffer, st.inputsPtr, STAGE_WORDS).slice();
}

// Move the row boundaries towards equal drawing time.
function stageBalance() {
  const share = st.workers.reduce((a, w) => a + w.ms, 0) / STAGE_WORKERS;
  const next = [...st.edges];
  for (let k = 1, b = 0, before = 0; k < STAGE_WORKERS; k++) {
    while (b < STAGE_WORKERS - 1 && before + st.workers[b].ms < share * k) before += st.workers[b++].ms;
    const part = Math.min(1, (share * k - before) / Math.max(0.01, st.workers[b].ms));
    const ideal = st.edges[b] + (st.edges[b + 1] - st.edges[b]) * part;
    const at = st.edges[k] + (ideal - st.edges[k]) * 0.3 + 0.5;
    next[k] = Math.floor(Math.max(next[k - 1] + 24, Math.min(H - 24 * (STAGE_WORKERS - k), at)));
  }
  st.edges = next;
}

// Before a tick: hand the core the newest finished stage picture.
function stageSupply() {
  if (!st.on) return;
  if (st.asked && st.pending === 0) {
    st.asked = false;
    st.have = st.workers.every((w) => w.ok);
    if (st.have) st.shown = st.picture.slice();
    st.song = st.inputs[0];
    stageBalance();
  }
  const now = stageInputs();
  if (!now || (st.have && now[0] !== st.song)) st.have = false;
  else if (st.have) {
    // While the next rows arrive, `picture` mixes two frames; keep the last whole one.
    new Uint8Array(wasm.memory.buffer, game, W * H * 4).set(st.shown);
    wasm.gh_stage_supplied(game);
  }
}

// After a tick: ask for the next picture once the last one is finished.
function stageRequest() {
  if (!st.on || st.asked) return;
  const inputs = stageInputs();
  if (!inputs) return;
  st.inputs = inputs;
  st.asked = true;
  st.pending = STAGE_WORKERS;
  st.workers.forEach((w, i) => w.thread.postMessage({ inputs, y0: st.edges[i], y1: st.edges[i + 1] }));
}

function loop(now) {
  requestAnimationFrame(loop);
  const dt = last ? now - last : 16.7;
  last = now;
  const e = wasm;
  const songMs = clockMs(now);
  const isRunning = e.gh_stat(game, 2) && ctx.state === 'running';
  if (isRunning && wasRunning > 2) note(perf.clockError, Math.abs(songMs - lastSongMs - dt));
  wasRunning = isRunning ? wasRunning + 1 : 0;
  lastSongMs = songMs;
  const { bits, whammy, tilt, bits2, whammy2, tilt2 } = input(e.gh_stat(game, 0));
  const t0 = performance.now();
  stageSupply();
  e.gh_tick(game, charts.ptr, charts.len, art.ptr, art.len, stage.ptr, stage.len, band.ptr, band.len,
    qb.ptr, qb.len, songMs, Math.round(Math.min(dt, 100) * 1000),
    (bits | (params.get('bot') === '1' ? IN_BOT : 0)) >>> 0, whammy, tilt,
    (bits2 | (params.get('bot') === '1' ? IN_BOT : 0)) >>> 0, whammy2, tilt2);
  note(perf.tick, performance.now() - t0);
  stageRequest();
  note(perf.frame, dt);
  const wanted = e.gh_stat(game, 16);
  const t1 = performance.now();
  sync();
  syncMovie();
  syncSave();
  if (wanted !== lastPreview) note(perf.previewSwitch, performance.now() - t1);
  lastPreview = wanted;
  image.data.set(new Uint8ClampedArray(e.memory.buffer, game, W * H * 4));
  if (movie.active) {
    screen.fillStyle = '#000';
    screen.fillRect(0, 0, W, H);
    if (movie.bitmap) {
      const wide = e.gh_stat(game, 21) !== 0;
      const w = wide ? W : Math.round(H * 4 / 3);
      screen.drawImage(movie.bitmap, Math.round((W - w) / 2), 0, w, H);
    }
  } else if (e.gh_stat(game, 21) !== 0) {
    screen.putImageData(image, 0, 0);
  } else {
    frameCtx.putImageData(image, 0, 0);
    screen.fillStyle = '#000';
    screen.fillRect(0, 0, W, H);
    const w = Math.round(H * 4 / 3);
    screen.drawImage(frameCanvas, Math.round((W - w) / 2), 0, w, H);
  }
  status.textContent = ctx.state === 'running' ? '' : 'Press a key or click for sound';
}

async function bytes(path) {
  const response = await fetch(path);
  return response.ok ? new Uint8Array(await response.arrayBuffer()) : new Uint8Array(0);
}

async function names(path) {
  const response = await fetch(path);
  if (!response.ok) return [];
  const json = await response.json();
  const list = Array.isArray(json) ? json : Object.values(json).find(Array.isArray) ?? [];
  return list.map((item) => item.name ?? item);
}

// Big data stays in wasm memory and goes to every tick as a (pointer, length) slice.
function pass(data) {
  const ptr = wasm.blood_alloc(Math.max(1, data.length), 16) >>> 0;
  if (!ptr) throw new Error('out of memory');
  new Uint8Array(wasm.memory.buffer, ptr, data.length).set(data);
  return { ptr, len: data.length };
}

async function start() {
  const [module, chartBytes, artBytes, stageBytes, bandBytes, qbBytes] = await Promise.all(
    ['gh3.wasm', 'data/charts.bin', 'data/art.bin', 'data/stage.bin', 'data/band.bin', 'data/qb.bin'].map(bytes));
  [songNames, sfxNames, menuNames, movieNames] = await Promise.all(
    ['data/songs.json', 'data/sfx.json', 'data/menu.json', 'data/movies.json'].map(names));
  wasm = (await WebAssembly.instantiate(module, {})).instance.exports;
  wasm.__wasm_call_ctors?.();
  game = wasm.blood_alloc(wasm.gh_size(), 16) >>> 0;
  if (!game) throw new Error('out of memory');
  wasm.gh_init(game);
  charts = pass(chartBytes);
  art = pass(artBytes);
  stage = pass(stageBytes); // empty if stage.bin was not built
  band = pass(bandBytes); // empty if band.bin was not built
  qb = pass(qbBytes); // empty if qb.bin was not built: plain song-list menu
  savePtr = wasm.blood_alloc(SAVE_CAP, 16) >>> 0;
  pendingSave = loadStoredSave();

  ctx = new AudioContext({ sampleRate: SR, latencyHint: 'interactive' });
  await ctx.audioWorklet.addModule('mixer.js');
  mixer = new AudioWorkletNode(ctx, 'mixer', { numberOfInputs: 0, outputChannelCount: [2] });
  mixer.connect(ctx.destination);
  mixer.port.onmessage = ({ data }) => {
    if (data && data.type === 'menuEnded' && menuOn) { menuLoading = false; requestMenuTrack(); }
  };
  sfxNames.forEach((name, id) => decode(`data/sfx/${name}.ogg`).then((clip) => {
    if (clip) send({ type: 'sfxData', id, clip }, buffersOf([clip]));
  }));
  const quitSave = () => {
    if (!wasm || !game) return;
    if ((wasm.gh_save_autosave(game) >>> 0) && (wasm.gh_save_size(game) >>> 0)) saveNow();
  };
  addEventListener('beforeunload', quitSave);
  addEventListener('pagehide', quitSave);

  const song = params.get('song');
  if (song !== null) {
    const index = songNames.indexOf(song);
    wasm.gh_start(game, index >= 0 ? index : Number(song), Number(params.get('diff') ?? 3));
  }
  window.__gh = {
    wasm, game, ctx, perf, clock, movie, stageThreads: st,
    stat: (id) => wasm.gh_stat(game, id),
    songMs: () => Math.floor(clock.shown * 1000 / SR),
    get loaded() { return loaded; },
  };
  stageStart();
  canvas.focus();
  requestAnimationFrame(loop);
}

start().catch((err) => {
  console.error(err);
  status.textContent = `Failed to start: ${err.message ?? err}`;
});
