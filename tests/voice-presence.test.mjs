import assert from 'node:assert/strict';
import test from 'node:test';
import { MiraVoicePresence } from '../frontend/js/voice-presence.js';

test('voice presence plays decoded speech through a lightweight audio graph', async () => {
  const sources = [];
  const orb = {
    dataset: {},
    style: { values: {}, setProperty(name, value) { this.values[name] = value; } },
    setAttribute(name, value) { this[name] = value; }
  };
  const status = { textContent: '' };
  const subtitle = { textContent: '' };
  const replayButton = { disabled: false };
  const stopButton = { disabled: false };
  const previous = {
    document: globalThis.document,
    window: globalThis.window,
    requestAnimationFrame: globalThis.requestAnimationFrame,
    cancelAnimationFrame: globalThis.cancelAnimationFrame
  };

  class MockAudioContext {
    state = 'running';
    destination = {};
    createGain() {
      return { gain: { value: 1 }, connect(node) { this.destination = node; } };
    }
    createAnalyser() {
      return { fftSize: 128, connect(node) { this.destination = node; }, getFloatTimeDomainData(data) { data.fill(0.1); } };
    }
    createBufferSource() {
      const source = { connect(node) { this.destination = node; }, start() { this.started = true; }, stop() {}, disconnect() {} };
      sources.push(source);
      return source;
    }
  }

  globalThis.document = {
    getElementById(id) {
      if (id === 'subtitles-text') return subtitle;
      if (id === 'btn-replay-speech') return replayButton;
      if (id === 'btn-stop-speech') return stopButton;
      return status;
    },
    querySelectorAll() { return [orb]; }
  };
  globalThis.window = { AudioContext: MockAudioContext };
  globalThis.requestAnimationFrame = () => 1;
  globalThis.cancelAnimationFrame = () => {};

  try {
    const voice = new MiraVoicePresence();
    assert.equal(replayButton.disabled, true);
    assert.equal(stopButton.disabled, true);
    await voice.init();
    let completed = false;
    await voice.speakWithAudio({ duration: 0.4 }, 'Guten Tag.', () => { completed = true; });

    assert.equal(sources[0].started, true);
    assert.equal(sources[0].destination.gain.value, 1.35);
    assert.equal(voice.currentState, 'speaking');
    assert.equal(replayButton.disabled, false);
    assert.equal(stopButton.disabled, false);
    assert.equal(subtitle.textContent, 'Guten Tag.');
    assert.ok(Number(orb.style.values['--voice-scale']) > 1);

    sources[0].onended();
    assert.equal(voice.currentState, 'idle');
    assert.equal(stopButton.disabled, true);
    assert.equal(status.textContent, 'Bereit');
    assert.equal(completed, true);
  } finally {
    for (const [name, value] of Object.entries(previous)) {
      if (value === undefined) delete globalThis[name];
      else globalThis[name] = value;
    }
  }
});
