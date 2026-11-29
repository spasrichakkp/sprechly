/* Where the page's audio plays. A plain <audio> goes to the system's default output; when
   that is a virtual device (BlackHole, Zoom, Teams …) the learner hears nothing, yet a tab
   shared in a video call still carries the sound, because Chrome captures a tab's audio
   before it reaches any device. So audio that must be heard picks a real speaker: the
   learner's choice, else the system output unless it is virtual. Chromium only
   (HTMLMediaElement.setSinkId); elsewhere the system output is used as before.
   The choice is a device preference: localStorage, not in ACCOUNT_SCOPED_KEYS. */

import { isVirtualMic as isVirtualDevice } from '../mic-helper.js';

export const SPEAKER_KEY = 'sprechly_speaker';
export const SYSTEM_OUTPUT = 'default';

const HEADPHONES = /airpod|headphone|headset|kopfhörer|buds|bluetooth|usb/i;
const BUILT_IN = /macbook|built-in|integriert|internal|lautsprecher|speakers/i;

export function canChooseSpeaker(win = globalThis) {
  return Boolean(win.HTMLMediaElement?.prototype && 'setSinkId' in win.HTMLMediaElement.prototype
    && win.navigator?.mediaDevices?.enumerateDevices);
}

/* Audio outputs; labels are empty until the site may use the microphone. */
export async function listSpeakers(win = globalThis) {
  let devices = [];
  try {
    devices = await win.navigator.mediaDevices.enumerateDevices();
  } catch (_) {
    return [];
  }
  return devices
    .filter(device => device.kind === 'audiooutput' && device.deviceId)
    .map(device => ({
      deviceId: device.deviceId,
      label: (device.label || '').replace(/^(Default|Standard)\s*-\s*/i, ''),
      isSystem: device.deviceId === SYSTEM_OUTPUT,
      isVirtual: isVirtualDevice(device.label),
    }));
}

/* The device id to play on: a stored choice that is still connected, else the system
   output, unless it is virtual and a physical speaker exists. */
export function chooseSpeaker(speakers, preferred = null) {
  if (preferred && speakers.some(speaker => speaker.deviceId === preferred)) return preferred;
  const system = speakers.find(speaker => speaker.isSystem);
  if (!system?.isVirtual) return SYSTEM_OUTPUT;
  const physical = speakers.filter(speaker => !speaker.isSystem && !speaker.isVirtual && speaker.deviceId !== 'communications');
  const pick = physical.find(speaker => HEADPHONES.test(speaker.label))
    || physical.find(speaker => BUILT_IN.test(speaker.label))
    || physical[0];
  return pick?.deviceId || SYSTEM_OUTPUT;
}

/* Send one media element to the device; a refused device keeps the system output. */
export async function routeToSpeaker(element, deviceId) {
  if (!element?.setSinkId || !deviceId) return;
  try {
    await element.setSinkId(deviceId === SYSTEM_OUTPUT ? '' : deviceId);
  } catch (err) {
    console.warn('[Sprechly] Speaker could not be selected:', err);
  }
}
