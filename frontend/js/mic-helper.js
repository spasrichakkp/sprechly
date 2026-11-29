/**
 * Smart Microphone Management & Virtual Audio Filter for Mira.
 * Prevents silent capture from virtual loopback drivers (BlackHole, Teams, Zoom)
 * and provides physical microphone prioritization with live level metering.
 */

const VIRTUAL_MIC_KEYWORDS = [
  'blackhole',
  'soundflower',
  'teams',
  'zoom',
  'virtual',
  'loopback',
  'aggregate',
  'cable',
  'vb-audio',
];

const PREFERRED_MIC_KEY = 'mira_preferred_mic';

export function preferredMicrophoneId() {
  return localStorage.getItem(PREFERRED_MIC_KEY);
}

export function isVirtualMic(label = '') {
  const l = (label || '').toLowerCase();
  return VIRTUAL_MIC_KEYWORDS.some(k => l.includes(k));
}

export async function enumerateMicrophones() {
  if (!navigator.mediaDevices?.enumerateDevices) return [];
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    return devices
      .filter(d => d.kind === 'audioinput')
      .map((d, index) => {
        const label = d.label || `Mikrofon ${index + 1}`;
        const virtual = isVirtualMic(label);
        const isBuiltIn = label.toLowerCase().includes('macbook') ||
                          label.toLowerCase().includes('built-in') ||
                          label.toLowerCase().includes('eingebaut') ||
                          label.toLowerCase().includes('internal');
        const isHeadset = label.toLowerCase().includes('airpod') ||
                          label.toLowerCase().includes('headset') ||
                          label.toLowerCase().includes('kopfhörer') ||
                          label.toLowerCase().includes('usb') ||
                          label.toLowerCase().includes('bluetooth');
        return {
          deviceId: d.deviceId,
          label,
          hasLabel: Boolean(d.label),
          isVirtual: virtual,
          isBuiltIn,
          isHeadset,
          groupId: d.groupId,
        };
      });
  } catch (err) {
    console.warn('[MiraMicHelper] Could not enumerate audio devices:', err);
    return [];
  }
}

export async function getOptimalMicrophoneId(preferredId = null) {
  const devices = await enumerateMicrophones();
  if (!devices.length) return null;

  // 1. If preferredId is specified and exists, use it
  if (preferredId) {
    const match = devices.find(d => d.deviceId === preferredId);
    if (match) return match.deviceId;
  }

  // 2. Check localStorage
  const storedId = preferredMicrophoneId();
  if (storedId) {
    const match = devices.find(d => d.deviceId === storedId);
    if (match && !match.isVirtual) return match.deviceId;
  }

  // Until permission reveals device names, use the operating system's input.
  if (devices.every(d => !d.hasLabel)) return 'default';

  // Respect the system input; do not silently switch to an attached headset.
  const systemDefault = devices.find(d => d.deviceId === 'default' && !d.isVirtual);
  if (systemDefault) return systemDefault.deviceId;

  // If the system input is virtual, prefer a physical microphone.
  const headset = devices.find(d => !d.isVirtual && d.isHeadset);
  if (headset) return headset.deviceId;

  const builtIn = devices.find(d => !d.isVirtual && d.isBuiltIn);
  if (builtIn) return builtIn.deviceId;

  const physical = devices.find(d => !d.isVirtual && d.deviceId !== 'default');
  if (physical) return physical.deviceId;

  const nonVirtualDefault = devices.find(d => !d.isVirtual);
  if (nonVirtualDefault) return nonVirtualDefault.deviceId;

  return devices[0]?.deviceId || null;
}

export async function populateMicrophoneSelect(selectElement, onChange = null, activeDeviceId = null) {
  if (!selectElement || typeof document === 'undefined' || !document.createElement) return;

  // Permission is requested only when the learner starts a call. Refresh with
  // the connected track ID afterwards so the menu reflects the actual input.
  const devices = await enumerateMicrophones();
  const selectedId = activeDeviceId || selectElement.value;

  selectElement.innerHTML = '';
  if (!devices.length) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'Kein Mikrofon gefunden';
    selectElement.appendChild(opt);
    return;
  }

  let optimalId = null;
  try {
    optimalId = await getOptimalMicrophoneId(selectedId);
  } catch (_) {}

  if (optimalId === 'default' && !devices.some(d => d.deviceId === 'default')) {
    const opt = document.createElement('option');
    opt.value = 'default';
    opt.textContent = '🎙️ Systemmikrofon';
    opt.selected = true;
    selectElement.appendChild(opt);
  }

  devices.forEach(d => {
    const opt = document.createElement('option');
    opt.value = d.deviceId;
    let prefix = '🎙️ ';
    let suffix = '';
    if (d.isVirtual) {
      prefix = '⚠️ ';
      suffix = ' (Virtuell · stumm)';
    } else if (d.isHeadset) {
      prefix = '🎧 ';
      suffix = ' (Headset)';
    } else if (d.isBuiltIn) {
      prefix = '💻 ';
      suffix = ' (Integriert)';
    }
    opt.textContent = `${prefix}${d.label}${suffix}`;
    if (d.deviceId === optimalId) {
      opt.selected = true;
    }
    selectElement.appendChild(opt);
  });

  selectElement.onchange = () => {
    const selectedId = selectElement.value;
    if (selectedId) {
      localStorage.setItem(PREFERRED_MIC_KEY, selectedId);
      // The settings page and the exam tab show the one choice.
      document.querySelectorAll?.('select[data-mic-select]').forEach(other => {
        if ([...other.options].some(option => option.value === selectedId)) other.value = selectedId;
      });
      console.log('[MiraMicHelper] Preferred microphone selected:', selectedId);
      if (typeof onChange === 'function') onChange(selectedId);
    }
  };
}

export async function getMicrophoneStream(preferredDeviceId = null) {
  let targetId = preferredDeviceId;
  if (!targetId) {
    try {
      targetId = await getOptimalMicrophoneId();
    } catch (_) {
      targetId = null;
    }
  }

  const audioConstraints = {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
    sampleRate: { ideal: 16000 },
    sampleSize: { ideal: 16 },
    channelCount: { ideal: 1 },
  };

  if (targetId && targetId !== 'default') {
    audioConstraints.deviceId = { exact: targetId };
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints });
    const track = stream?.getAudioTracks?.()[0];
    if (track) {
      console.log(`[MiraMicHelper] Connected microphone: "${track.label || 'Default'}" (muted=${track.muted})`);
      if (track.muted) {
        console.warn('[MiraMicHelper] Warning: audio track is muted at hardware/system level.');
      }
    }
    return stream;
  } catch (err) {
    console.warn('[MiraMicHelper] Could not open exact microphone, falling back to standard audio:', err);
    return navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        sampleRate: { ideal: 16000 },
        sampleSize: { ideal: 16 },
        channelCount: { ideal: 1 },
      },
    });
  }
}
