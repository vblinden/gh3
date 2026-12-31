import assert from 'node:assert/strict';
globalThis.sampleRate = 44100;
globalThis.currentFrame = 0;
let Reg = null;
globalThis.registerProcessor = (name, cls) => { if (name === 'mixer') Reg = cls; };
class Base {
  constructor() {
    this.posted = [];
    this.port = { postMessage: (m) => this.posted.push(m), onmessage: null };
  }
}
globalThis.AudioWorkletProcessor = Base;
await import('../port/web/mixer.js');
assert.ok(Reg, 'mixer registered');
const m = new Reg();
const msg = (d) => m.port.onmessage({ data: d });
function block(n = 128) {
  const l = new Float32Array(n), r = new Float32Array(n);
  m.process([], [[l, r]]);
  globalThis.currentFrame += n;
  return [l, r];
}
msg({ type: 'gains', gains: [0, 0, 0], pitch: 1, stereo: true, previewGain: 1 });
// menu music: 22050 Hz clip ramp of 1.0, gain 0.5
let clipL = new Float32Array(40000).fill(1);
let clipR = new Float32Array(40000).fill(1);
msg({ type: 'menuOn', on: true, gain: 0.5 });
msg({ type: 'menuClip', clip: [clipL, clipR], rate: 22050 });
let [l, r] = block(256);
for (let i = 0; i < 20; i++) [l, r] = block(256);
assert.ok(Math.abs(l[0] - 0.5) < 0.05 && Math.abs(r[0] - 0.5) < 0.05, `menu level ${l[0]}`);
msg({ type: 'menuGain', gain: 0.25 });
for (let i = 0; i < 20; i++) [l, r] = block(256);
assert.ok(Math.abs(l[0] - 0.25) < 0.02, `menu gain ${l[0]}`);
// stereo -> mono downmix: left-only clip
clipL = new Float32Array(40000).fill(1); clipR = new Float32Array(40000).fill(0);
msg({ type: 'menuClip', clip: [clipL, clipR], rate: 22050 });
msg({ type: 'gains', gains: [0, 0, 0], pitch: 1, stereo: true, previewGain: 1 });
for (let i = 0; i < 20; i++) [l, r] = block(256);
assert.ok(l[100] > 0.2 && r[100] < 0.02, `stereo l=${l[100]} r=${r[100]}`);
msg({ type: 'gains', gains: [0, 0, 0], pitch: 1, stereo: false, previewGain: 1 });
for (let i = 0; i < 20; i++) [l, r] = block(256);
assert.ok(Math.abs(l[100] - r[100]) < 1e-5 && l[100] > 0.1, `mono l=${l[100]} r=${r[100]}`);
// preview gain
msg({ type: 'menuOn', on: false, gain: 0 });
msg({ type: 'gains', gains: [0, 0, 0], pitch: 1, stereo: true, previewGain: 0.5 });
msg({ type: 'stopPreview' });
msg({ type: 'preview', clip: [new Float32Array(40000).fill(1), new Float32Array(40000).fill(0)] });
for (let i = 0; i < 30; i++) [l, r] = block(256);
assert.ok(Math.abs(l[100] - 0.5) < 0.03, `preview gain l=${l[100]}`);
// sfx gain
msg({ type: 'stopPreview' });
for (let i = 0; i < 50; i++) block(256);
msg({ type: 'sfxData', id: 3, clip: [new Float32Array(1000).fill(1), new Float32Array(1000).fill(1)] });
msg({ type: 'sfx', id: 3, gain: 0.3 });
[l, r] = block(64);
assert.ok(Math.abs(l[0] - 0.3) < 0.01, `sfx ${l[0]}`);
// menu end message once
let short = new Float32Array(100).fill(1);
msg({ type: 'menuOn', on: true, gain: 1 });
msg({ type: 'menuClip', clip: [short, short], rate: 44100 });
for (let i = 0; i < 5; i++) block(128);
assert.equal(m.posted.filter((x) => x.type === 'menuEnded').length, 1);
console.log('mixer tests OK');
// Movie audio: a serial starts at the requested time, plays, pauses and
// resumes, and a seek moves the position.
{
  const m2 = new Reg();
  const post = (d) => m2.port.onmessage({ data: d });
  const block2 = (n = 256) => {
    const l = new Float32Array(n), r = new Float32Array(n);
    m2.process([], [[l, r]]);
    return [l, r];
  };
  let [l, r] = block2(64);
  assert.ok(Math.abs(l[0]) < 1e-6);
  // 22050 Hz clip: sample value is position / 44100, so the output value
  // also tells which position the mixer is reading.
  const len = 48000;
  const ramp = new Float32Array(len);
  for (let i = 0; i < len; i++) ramp[i] = i / 44100;
  post({ type: 'movieSync', active: true, paused: false, timeMs: 1000, serial: 7, index: 4 });
  post({ type: 'movieClip', clip: [ramp, ramp], rate: 22050, serial: 7 });
  for (let i = 0; i < 30; i++) [l, r] = block2(256);
  // 1 s at 22050 Hz = 22050 frames into the clip; level has faded in.
  assert.ok(Math.abs(l[0] - 0.5) < 0.12 && Math.abs(r[0] - 0.5) < 0.12, `movie start ${l[0]}`);
  post({ type: 'movieSync', active: true, paused: true, timeMs: 1000, serial: 7, index: 4 });
  for (let i = 0; i < 30; i++) [l, r] = block2(256);
  assert.ok(Math.abs(l[0]) < 0.01, `movie paused ${l[0]}`);
  post({ type: 'movieSync', active: true, paused: false, timeMs: 1000, serial: 7, index: 4 });
  for (let i = 0; i < 30; i++) [l, r] = block2(256);
  assert.ok(Math.abs(l[0] - 0.5) < 0.12, `movie resumed ${l[0]}`);
  // A seek to 2 s puts the ramp at 2.0 in the output again.
  post({ type: 'movieSync', active: true, paused: false, timeMs: 2000, serial: 7, index: 4 });
  for (let i = 0; i < 30; i++) [l, r] = block2(256);
  assert.ok(Math.abs(l[0] - 1.0) < 0.2, `movie seek ${l[0]}`);
  post({ type: 'movieSync', active: false, paused: false, timeMs: 0, serial: 7, index: 4 });
  for (let i = 0; i < 30; i++) [l, r] = block2(256);
  assert.ok(Math.abs(l[0]) < 0.01, `movie stopped ${l[0]}`);
  console.log('movie mixer tests OK');
}
