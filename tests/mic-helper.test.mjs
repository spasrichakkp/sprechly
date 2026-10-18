import test from 'node:test';
import assert from 'node:assert/strict';
import { getOptimalMicrophoneId, getMicrophoneStream, populateMicrophoneSelect } from '../frontend/js/mic-helper.js';

let devices = [];
let captured;
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {
  mediaDevices: {
    enumerateDevices: async () => devices,
    getUserMedia: async constraints => { captured = constraints; return { getAudioTracks: () => [] }; },
  },
}});
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.document = { createElement: () => ({}) };

test('unnamed inputs use the system default until microphone permission reveals labels', async () => {
  devices = [{ kind: 'audioinput', deviceId: 'unknown-device', label: '' }];
  assert.equal(await getOptimalMicrophoneId(), 'default');
  await getMicrophoneStream();
  assert.equal(captured.audio.deviceId, undefined);
  assert.equal(captured.audio.echoCancellation, true);
});

test('refreshing the microphone menu reflects the connected device without another permission request', async () => {
  devices = [
    { kind: 'audioinput', deviceId: 'headset', label: 'USB Headset' },
    { kind: 'audioinput', deviceId: 'builtin', label: 'MacBook Microphone' },
  ];
  captured = null;
  const options = [];
  const select = { value: 'headset', appendChild: option => options.push(option) };
  await populateMicrophoneSelect(select, null, 'builtin');
  assert.equal(options.find(option => option.selected).value, 'builtin');
  assert.match(options.find(option => option.selected).textContent, /MacBook/);
  assert.equal(captured, null);
});

test('a plugged-in headset does not silently replace the system microphone', async () => {
  devices = [
    { kind: 'audioinput', deviceId: 'default', label: 'Default - MacBook Microphone' },
    { kind: 'audioinput', deviceId: 'headset', label: 'USB Headset' },
  ];
  assert.equal(await getOptimalMicrophoneId(), 'default');
  assert.equal(await getOptimalMicrophoneId('headset'), 'headset');
});
