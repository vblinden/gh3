// Audio worklet: the mixer of native/audio.c. Change both together.
// Positions are frames at 44100 Hz.
const DRIFT_MAX = 1764; // how far a whammy may take the guitar from the other stems (40 ms)
const XFADE = 441;
const VOICES = 16;

class Mixer extends AudioWorkletProcessor {
  constructor() {
    super();
    this.alpha = 1 - Math.exp(-1 / (0.004 * sampleRate));
    this.stems = [null, null, null]; // each [left, right]
    this.pos = 0;
    this.running = false;
    this.startAt = 0;
    this.level = 0;
    this.gain = [1, 1, 1];
    this.gainTo = [1, 1, 1];
    this.pitch = 1;
    this.pitchTo = 1;
    this.drift = 0;
    this.oldDrift = 0;
    this.fade = 0;
    this.previews = [0, 1].map(() => ({ clip: null, pos: 0, level: 0, target: 0 }));
    this.previewGain = 1;
    this.stereo = true;
    this.menuClip = null;
    this.menuRate = 22050;
    this.menuPos = 0;
    this.menuLevel = 0;
    this.menuTarget = 0;
    this.menuGain = 0.89;
    this.menuActive = false;
    this.menuEnded = false;
    // Movie audio, synced to the game's movie clock (gh_stat 27..31).
    this.movieClip = null;
    this.movieRate = 22050;
    this.moviePos = 0;
    this.movieLevel = 0;
    this.movieActive = false;
    this.moviePaused = false;
    this.movieSerial = -1;
    this.movieClipSerial = -1;
    this.movieTimeMs = 0;
    this.sfx = [];
    this.voices = [];
    this.port.onmessage = ({ data: m }) => this.message(m);
  }

  message(m) {
    if (m.type === 'stems') this.stems = m.stems;
    else if (m.type === 'rewind') {
      this.pos = m.pos;
      this.drift = this.fade = this.level = 0;
      this.running = false;
    } else if (m.type === 'play') {
      this.pos = m.pos;
      this.startAt = m.at;
      this.running = true;
    } else if (m.type === 'pause') this.running = false;
    else if (m.type === 'gains') {
      this.gainTo = m.gains;
      this.pitchTo = m.pitch;
      if (m.stereo !== undefined) this.stereo = !!m.stereo;
      if (m.previewGain !== undefined) this.previewGain = m.previewGain;
    } else if (m.type === 'menuOn') {
      this.menuActive = !!m.on;
      this.menuTarget = m.on ? 1 : 0;
      if (typeof m.gain === 'number') this.menuGain = m.gain;
      if (!m.on) {
        this.menuClip = null;
        this.menuPos = 0;
        this.menuLevel = 0;
        this.menuEnded = false;
      }
    } else if (m.type === 'menuGain') this.menuGain = m.gain;
    else if (m.type === 'menuClip') {
      this.menuClip = m.clip;
      this.menuRate = m.rate || 22050;
      this.menuPos = 0;
      this.menuLevel = 0;
      this.menuEnded = false;
      this.menuTarget = this.menuActive ? 1 : 0;
    } else if (m.type === 'movieClip') {
      this.movieClip = m.clip;
      this.movieRate = m.rate || 22050;
      this.movieClipSerial = m.serial !== undefined ? m.serial : -1;
      this.movieLevel = 0;
      this.moviePos = Math.max(0, this.movieTimeMs * this.movieRate / 1000);
    } else if (m.type === 'movieSync') {
      this.movieActive = !!m.active;
      this.moviePaused = !!m.paused;
      if (m.active) {
        this.movieTimeMs = Math.max(0, m.timeMs || 0);
        const want = this.movieTimeMs * this.movieRate / 1000;
        if (m.serial !== this.movieSerial) {
          this.movieSerial = m.serial;
          this.moviePos = want;
        } else if (this.movieClip && Math.abs(this.moviePos - want) > this.movieRate * 0.12) {
          this.moviePos = want;
        }
      } else {
        this.moviePaused = false;
      }
    } else if (m.type === 'stopPreview') this.previews.forEach((p) => { p.target = 0; });
    else if (m.type === 'preview') {
      const [a, b] = this.previews;
      a.target = b.target = 0;
      Object.assign(a.level <= b.level ? a : b, { clip: m.clip, pos: 0, level: 0, target: 1 });
    } else if (m.type === 'sfxData') this.sfx[m.id] = m.clip;
    else if (m.type === 'sfx' && this.sfx[m.id]) {
      if (this.voices.length >= VOICES) this.voices.shift();
      this.voices.push({ clip: this.sfx[m.id], pos: 0, gain: m.gain });
    }
  }

  approach(v, to) {
    v += (to - v) * this.alpha;
    return Math.abs(to - v) < 1e-4 ? to : v;
  }

  // The guitar stem bends by reading at its own rate. When it gets DRIFT_MAX from
  // the other stems, or the bend ends, it crossfades back to their position.
  guitar(out) {
    this.pitch = this.approach(this.pitch, this.pitchTo);
    if (Math.abs(this.pitch - 1) < 0.002 && this.pitchTo === 1) this.pitch = 1;
    if (!this.fade && (Math.abs(this.drift) > DRIFT_MAX || (this.pitch === 1 && this.drift !== 0))) {
      this.oldDrift = this.drift;
      this.drift = 0;
      this.fade = XFADE;
    }
    const t = this.fade / XFADE;
    const clip = this.stems[0];
    for (let ch = 0; ch < 2; ch++) {
      let s = 0;
      if (clip) {
        s = lerp(clip[ch], this.pos + this.drift);
        if (this.fade) s += (lerp(clip[ch], this.pos + this.oldDrift) - s) * t;
      }
      out[ch] = s;
    }
    if (this.fade) { this.fade--; this.oldDrift += this.pitch - 1; }
    this.drift += this.pitch - 1;
  }

  process(inputs, outputs) {
    const [left, right] = outputs[0];
    const g = [0, 0];
    for (let f = 0; f < left.length; f++) {
      const run = this.running && currentFrame + f >= this.startAt;
      let l = 0, r = 0;
      this.level = this.approach(this.level, run ? 1 : 0);
      for (let s = 0; s < 3; s++) this.gain[s] = this.approach(this.gain[s], this.gainTo[s]);
      if (run || this.level > 0) {
        this.guitar(g);
        l = g[0] * this.gain[0];
        r = g[1] * this.gain[0];
        for (let s = 1; s < 3; s++) {
          const clip = this.stems[s];
          if (!clip) continue;
          l += at(clip[0], this.pos) * this.gain[s];
          r += at(clip[1], this.pos) * this.gain[s];
        }
        l *= this.level;
        r *= this.level;
        this.pos++;
      }
      for (const p of this.previews) {
        if (p.level === 0 && p.target === 0) continue;
        p.level = this.approach(p.level, p.target);
        const pg = p.level * this.previewGain;
        l += at(p.clip[0], p.pos) * pg;
        r += at(p.clip[1], p.pos) * pg;
        if (++p.pos >= p.clip[0].length) p.pos = 0;
      }
      for (const v of this.voices) {
        l += at(v.clip[0], v.pos) * v.gain;
        r += at(v.clip[1], v.pos) * v.gain;
        v.pos++;
      }
      if (this.voices.length) this.voices = this.voices.filter((v) => v.pos < v.clip[0].length);
      if (this.menuClip && !this.menuEnded) {
        this.menuLevel = this.approach(this.menuLevel, this.menuTarget);
        if (this.menuLevel > 0 || this.menuTarget > 0) {
          const mg = this.menuLevel * this.menuGain;
          l += lerp(this.menuClip[0], this.menuPos) * mg;
          r += lerp(this.menuClip[1], this.menuPos) * mg;
          this.menuPos += this.menuRate / sampleRate;
          if (this.menuPos >= this.menuClip[0].length) {
            this.menuPos = 0;
            this.menuEnded = true;
            if (this.menuActive) this.port.postMessage({ type: 'menuEnded' });
          }
        }
      }
      if (this.movieClip) {
        const on = this.movieActive && !this.moviePaused && this.movieClipSerial === this.movieSerial;
        this.movieLevel = this.approach(this.movieLevel, on ? 1 : 0);
        if (this.movieLevel > 0.0001 && this.moviePos < this.movieClip[0].length) {
          l += lerp(this.movieClip[0], this.moviePos) * this.movieLevel;
          r += lerp(this.movieClip[1], this.moviePos) * this.movieLevel;
          if (!this.moviePaused) this.moviePos += this.movieRate / sampleRate;
        }
      }
      if (!this.stereo) { const m = (l + r) * 0.5; l = m; r = m; }
      left[f] = l;
      right[f] = r;
    }
    return true;
  }
}

function at(samples, i) {
  return i >= 0 && i < samples.length ? samples[i] : 0;
}

function lerp(samples, p) {
  const i = Math.floor(p), t = p - i;
  return at(samples, i) * (1 - t) + at(samples, i + 1) * t;
}

registerProcessor('mixer', Mixer);
