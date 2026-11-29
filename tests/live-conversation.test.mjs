import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import { MiraLiveConversation } from '../frontend/js/live-conversation.js';

const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    value: id === 'live-provider' ? 'openrouter' : 'balanced',
    style: { setProperty() {} }, dataset: {}, textContent: '',
    addEventListener() {}, setAttribute() {},
  });
  return elements.get(id);
}
globalThis.document = { getElementById: element, body: { classList: { add() {}, remove() {} } } };
globalThis.window = { isSecureContext: true, addEventListener() {} };
globalThis.WebSocket = { OPEN: 1 };
globalThis.fetch = async () => ({ ok: true, json: async () => ({ configured: true }) });

function fixture() {
  const app = {
    voice: { setState() {}, setLiveAudioLevel() {} },
    speech: {
      neuralVoice: 'de-DE-SeraphinaMultilingualNeural',
      calculateTtsParams: () => ({ rateParam: '+0%', volumeParam: '+25%', pitchParam: '+0Hz' }),
      stopListening() {}, stopSpeaking() {},
    },
  };
  const live = new MiraLiveConversation(app);
  live.transport = 'openrouter';
  live.active = true;
  const sent = [];
  live.socket = { readyState: 1, bufferedAmount: 0, send(data) { sent.push(data); }, close() {} };
  live.updateTranscript = () => {};
  return { live, sent, app };
}

test('VAD waits for sustained speech, keeps preroll, commits after a pause', () => {
  const { live, sent } = fixture();
  const frame = (rms) => live.captureFrame({ pcm: new Int16Array(480).buffer, rms });
  for (let i = 0; i < 15; i++) frame(0.002);
  for (let i = 0; i < 5; i++) frame(0.1);
  assert.equal(sent.length, 0);
  frame(0.1);
  const commands = () => sent.filter(x => typeof x === 'string').map(JSON.parse);
  assert.deepEqual(commands().map(x => x.type), ['cancel', 'speech_start']);
  assert.equal(sent.filter(x => x instanceof ArrayBuffer).length, 15);
  for (let i = 0; i < 22; i++) frame(0.001);
  assert.equal(commands().some(x => x.type === 'commit'), false);
  frame(0.001);
  assert.equal(commands().at(-1).type, 'commit');
  assert.equal(live.userSpeaking, false);
  live.stop();
});

test('the connection chosen in the settings is kept, also over the server preference', async () => {
  const saved = new Map([['mira_live_provider', 'livekit']]);
  const storage = { getItem: key => saved.get(key) ?? null, setItem: (key, value) => saved.set(key, value) };
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  Object.defineProperty(globalThis, 'localStorage', { value: storage, configurable: true });
  const { fetch } = globalThis;
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ configured: true, preferred_provider: 'pipecat' }) });
  const changes = {};
  for (const id of ['live-provider', 'live-pace']) element(id).addEventListener = (name, fn) => { changes[id] = fn; };
  try {
    const live = new MiraLiveConversation({ voice: {}, speech: {} });
    await live.loadAvailability();
    assert.equal(live.provider.value, 'livekit');

    live.pace.value = 'patient';
    changes['live-pace']();
    assert.equal(saved.get('mira_live_pace'), 'patient');

    saved.delete('mira_live_provider'); // nothing chosen: the server's preference counts
    await live.loadAvailability();
    assert.equal(live.provider.value, 'pipecat');
  } finally {
    globalThis.fetch = fetch;
    if (previous) Object.defineProperty(globalThis, 'localStorage', previous);
    else delete globalThis.localStorage;
    for (const id of ['live-provider', 'live-pace']) element(id).addEventListener = () => {};
    element('live-provider').value = 'openrouter';
    element('live-pace').value = 'balanced';
  }
});

test('interrupt stops every scheduled audio source and rejects late chunks', () => {
  const { live } = fixture();
  let stopped = 0;
  live.turnId = 8;
  live.sources.add({ stop() { stopped++; }, disconnect() {} });
  live.playPCM = () => { throw new Error('Stale audio was played'); };
  live.interrupt();
  live.handleOpenRouterEvent({ type: 'audio', turn_id: 8, data: 'AAAA' });
  assert.equal(stopped, 1);
  assert.equal(live.sources.size, 0);
  live.stop();
});

test('PCM sample split across chunks preserves little-endian signed values', () => {
  const { live } = fixture();
  const buffers = [];
  const starts = [];
  live.analyser = {};
  live.audioContext = {
    currentTime: 1,
    createBuffer(channels, count, rate) {
      assert.equal(rate, 24000);
      const samples = new Float32Array(count);
      buffers.push(samples);
      return { duration: count / rate, getChannelData: () => samples };
    },
    createBufferSource: () => ({ connect() {}, disconnect() {}, stop() {}, start(at) { starts.push(at); } }),
    close: async () => {},
  };
  live.playPCM(Buffer.from([0xff]).toString('base64'));
  assert.equal(buffers.length, 0);
  live.playPCM(Buffer.from([0x7f, 0x00, 0x80]).toString('base64'));
  assert.deepEqual([...buffers[0]], [32767 / 32768, -1]);
  live.playPCM(Buffer.from([0x00, 0x00]).toString('base64'));
  assert.ok(starts[1] >= starts[0] + 2 / 24000);
  live.stop();
});

test('live streamed audio uses the same output gain as replay', () => {
  const { live } = fixture();
  const destination = {};
  const analyser = { connect(target) { this.target = target; } };
  const gain = { gain: { value: 1 }, connect(target) { this.target = target; }, disconnect() {} };
  live.analyser = analyser;
  live.audioContext = {
    destination,
    createGain: () => gain,
  };

  live.connectOutputChain();

  assert.equal(analyser.target, gain);
  assert.equal(gain.gain.value, 1.35);
  assert.equal(gain.target, destination);

  live.disconnectOutputChain();
  assert.equal(live.playbackGain, null);
  assert.equal(live.playbackCompressor, null);
});

test('ending while microphone permission is pending stops a late stream', async () => {
  const { live } = fixture();
  live.active = false;
  let resolveMic;
  let stopped = 0;
  let closed = 0;
  globalThis.AudioContext = class {
    resume = async () => {};
    close = async () => { closed++; };
  };
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {
    mediaDevices: { getUserMedia: () => new Promise(resolve => { resolveMic = resolve; }) },
  } });
  const starting = live.start();
  await new Promise(resolve => setImmediate(resolve)); // until the permission prompt is up
  live.stop();
  resolveMic({ getTracks: () => [{ stop() { stopped++; } }] });
  await starting;
  assert.equal(stopped, 1);
  assert.equal(closed, 2); // playback and capture
  assert.equal(live.active, false);
});

test('Mira plays at the device rate while the microphone is captured at 16 kHz', async () => {
  const { live } = fixture();
  live.active = false;
  const asked = [];
  globalThis.AudioContext = class {
    constructor(options) { this.sampleRate = options.sampleRate || 48000; asked.push(options.sampleRate); }
    resume = async () => {};
    close = async () => {};
  };
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {
    mediaDevices: { getUserMedia: () => new Promise(() => {}) },
  } });
  void live.start();
  await Promise.resolve();
  assert.deepEqual(asked, [undefined, 16000]);
  assert.equal(live.audioContext.sampleRate, 48000);
  assert.equal(live.captureContext.sampleRate, 16000);

  const nativeWebSocket = globalThis.WebSocket;
  const nativeLocation = globalThis.location;
  const sockets = [];
  globalThis.WebSocket = class { static OPEN = 1; sent = []; constructor() { sockets.push(this); } send(value) { this.sent.push(value); } close() {} };
  globalThis.location = { protocol: 'http:', host: 'localhost' };
  try {
    live.capture = { disconnect() {} };
    live.abort = new AbortController();
    await live.connectLiveSocket('pipecat', 'free_conversation', live.generation);
    sockets[0].onopen();
    assert.equal(JSON.parse(sockets[0].sent[0]).sample_rate, 16000);
  } finally {
    live.stop();
    globalThis.WebSocket = nativeWebSocket;
    if (nativeLocation === undefined) delete globalThis.location;
    else globalThis.location = nativeLocation;
  }
});

test('mute disables the actual microphone track and discards unfinished input', () => {
  const { live, sent } = fixture();
  const track = { enabled: true, stop() {} };
  live.microphone = { getAudioTracks: () => [track], getTracks: () => [track] };
  live.userSpeaking = true;
  live.setMuted(true);
  assert.equal(track.enabled, false);
  assert.equal(live.userSpeaking, false);
  assert.equal(JSON.parse(sent.at(-1)).type, 'cancel');
  live.stop();
});

test('capture worklet emits 20 ms PCM frames with measured energy', () => {
  let Processor;
  const messages = [];
  const context = {
    sampleRate: 24000,
    AudioWorkletProcessor: class { port = { postMessage(data) { messages.push(data); } }; },
    registerProcessor(name, klass) { Processor = klass; },
    Int16Array, Math,
  };
  vm.runInNewContext(readFileSync(new URL('../frontend/js/live-capture-worklet.js', import.meta.url), 'utf8'), context);
  const capture = new Processor();
  capture.process([[new Float32Array(960).fill(.5)]]);
  assert.equal(messages.length, 2);
  assert.equal(messages[0].pcm.byteLength, 960);
  assert.equal(messages[0].rms, .5);
});

test('Pipecat streams silence continuously without replaying preroll', () => {
  const { live, sent } = fixture();
  live.transport = 'pipecat';
  for (let i = 0; i < 20; i++) live.captureFrame({ pcm: new Int16Array(480).buffer, rms: i < 14 ? 0 : 0.1 });
  assert.equal(sent.filter(x => x instanceof ArrayBuffer).length, 20);
  live.stop();
});

test('Pipecat marks low-confidence speech for repetition without saving it as learner text', () => {
  const { live } = fixture();
  const transcriptWrites = [];
  live.transport = 'pipecat';
  live.turnId = 6;
  live.updateTranscript = (...args) => transcriptWrites.push(args);

  live.handleOpenRouterEvent({
    type: 'user_speech_stop',
    turn_id: 6,
    text: '',
    transcription_uncertain: true,
    transcription_confidence: 0.2,
  });

  assert.equal(transcriptWrites.length, 0);
  assert.match(element('live-detail').textContent, /nicht sicher verstanden/);
  assert.match(element('live-status').textContent, /Mira antwortet/);
  live.stop();
});

test('Pipecat routes typed turns and interruption controls through its socket', () => {
  const { live, sent } = fixture();
  live.transport = 'pipecat';
  assert.equal(live.sendText('Hallo Mira'), true);
  const commands = sent.map(JSON.parse);
  assert.equal(commands[0].type, 'cancel');
  assert.equal(commands[1].type, 'text');
  assert.equal(commands[1].turn_id, live.turnId);
  live.handleOpenRouterEvent({ type: "user_text_start", turn_id: 4 });
  assert.equal(live.turnId, 4);
  live.interrupt();
  assert.equal(JSON.parse(sent.at(-1)).type, 'cancel');
  live.stop();
});

test('Pipecat voice mode commands update the visible teaching mode', () => {
  const { live, app } = fixture();
  live.transport = 'pipecat';
  live.turnId = 2;
  app.parseConversationModeCommand = text => text === 'Mode 2: Lehrer' ? 'guided_practice' : null;
  app.setCorrectionMode = mode => { app.correctionMode = mode; };

  live.handleOpenRouterEvent({
    type: 'user_speech_stop',
    turn_id: 2,
    text: 'Mode 2: Lehrer',
  });

  assert.equal(app.correctionMode, 'guided_practice');
  live.stop();
});

test('Pipecat reconnect context keeps recent roles and caps the submitted transcript', () => {
  const { live } = fixture();
  live.rows = new Map(Array.from({ length: 23 }, (_, index) => [
    `user-${index + 1}`,
    { role: 'user', text: index === 22 ? '  Ich wohne in Dresden.  ' : `Satz ${index + 1}`.repeat(80) },
  ]));
  const history = live.getRecentConversationHistory();
  assert.equal(history.length, 20);
  assert.equal(history[0].content, `Satz 4`.repeat(80).slice(0, 800));
  assert.deepEqual(history.at(-1), { role: 'user', content: 'Ich wohne in Dresden.' });
  live.stop();
});

test('Pipecat socket loss schedules bounded recovery without ending the call', () => {
  const { live } = fixture();
  const timers = [];
  const nativeTimeout = globalThis.setTimeout;
  const track = { enabled: true, stop() {} };
  const socket = { readyState: 1, bufferedAmount: 0, close() {}, send() {} };
  live.transport = 'pipecat';
  live.generation = 7;
  live.connectScenario = 'free_conversation';
  live.socket = socket;
  live.microphone = { getAudioTracks: () => [track], getTracks: () => [track] };
  live.hasConnected = true;
  live.active = true;
  globalThis.setTimeout = (callback, delay) => {
    timers.push({ callback, delay });
    return { scheduled: timers.length };
  };
  try {
    live.handlePipecatSocketFailure(7, socket, 'network drop');
    assert.equal(live.active, true);
    assert.equal(live.connecting, true);
    assert.equal(live.reconnecting, true);
    assert.equal(live.reconnectAttempts, 1);
    assert.equal(track.enabled, false);
    assert.equal(timers.length, 1);
    assert.equal(timers[0].delay, 450);
    assert.match(element('live-status').textContent, /Versuch 1 von 3/);
  } finally {
    globalThis.setTimeout = nativeTimeout;
    live.stop();
  }
});

test('Pipecat heartbeat accepts a delayed pong still in flight', () => {
  const { live } = fixture();
  live.transport = 'pipecat';
  live.pingSequence = 12;
  live.lastPongSequence = 10;
  live.lastPongAt = 0;

  live.handleOpenRouterEvent({ type: 'pong', ping_id: 11 });

  assert.equal(live.lastPongSequence, 11);
  assert.ok(live.lastPongAt > 0);
  live.stop();
});


test('Pipecat empty detection never leaves the conversation waiting for a reply', () => {
  const { live } = fixture();
  live.transport = 'pipecat';
  live.turnId = 2;
  live.armResponseWatchdog = () => { throw Error('No response is expected'); };
  live.handleOpenRouterEvent({ type: 'user_speech_stop', turn_id: 2, text: '' });
  assert.match(element('live-status').textContent, /Bitte sprich noch einmal/);
  assert.equal(live.responseWatchdogTimer, null);
  live.stop();
});

test('LiveKit routes typed turns and cancellation through Room publishData', () => {
  const { live } = fixture();
  live.transport = 'livekit';
  const published = [];
  live.livekitRoom = {
    state: 'connected',
    localParticipant: {
      publishData(payload) {
        published.push(JSON.parse(new TextDecoder().decode(payload)));
      },
      setMicrophoneEnabled: async () => {},
    },
    disconnect() {},
  };

  live.sendText('Ich suche eine Wohnung in Berlin.');
  assert.equal(published.length, 2);
  assert.equal(published[0].type, 'cancel');
  assert.equal(published[1].type, 'text');
  assert.equal(published[1].text, 'Ich suche eine Wohnung in Berlin.');

  live.interrupt();
  assert.equal(published.length, 3);
  assert.equal(published[2].type, 'cancel');
  live.stop();
});

test('LiveKit updates transcript and whiteboard from incoming data packets', () => {
  const { live } = fixture();
  live.transport = 'livekit';
  const transcripts = [];
  live.updateTranscript = (id, role, text) => transcripts.push({ id, role, text });

  live.handleOpenRouterEvent({
    type: 'user_speech_start',
    turn_id: 1,
  });
  assert.equal(live.userSpeaking, true);

  live.handleOpenRouterEvent({
    type: 'user_speech_stop',
    turn_id: 1,
    text: 'Wie viel kostet die Miete?',
  });
  assert.equal(live.userSpeaking, false);
  assert.deepEqual(transcripts[0], {
    id: 'user-1',
    role: 'user',
    text: 'Wie viel kostet die Miete?',
  });

  live.handleOpenRouterEvent({
    type: 'transcript',
    turn_id: 1,
    delta: 'Die Warmmiete beträgt 850 Euro.',
  });
  assert.deepEqual(transcripts[1], {
    id: 'assistant-1',
    role: 'teacher',
    text: 'Die Warmmiete beträgt 850 Euro.',
  });

  live.handleOpenRouterEvent({
    type: 'response_done',
    turn_id: 1,
  });
  assert.equal(live.outputDone, true);
  live.stop();
});

test('LiveKit mute toggles room local participant microphone', async () => {
  const { live } = fixture();
  live.transport = 'livekit';
  let micEnabled = true;
  live.livekitRoom = {
    state: 'connected',
    localParticipant: {
      setMicrophoneEnabled: async (enabled) => { micEnabled = enabled; },
      publishData() {},
    },
    disconnect() {},
  };

  live.setMuted(true);
  assert.equal(micEnabled, false);
  assert.equal(live.muted, true);

  live.setMuted(false);
  assert.equal(micEnabled, true);
  assert.equal(live.muted, false);
  live.stop();
});

test('LiveKit waits for the Pipecat agent state before polling-ready status', async () => {
  const { live } = fixture();
  const nativeFetch = globalThis.fetch;
  live.abort = new AbortController();
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => ({ status: 'connected', message: 'Mira verbunden' }),
  });
  try {
    await live.waitForLiveKitAgent('session-test', live.generation);
  } finally {
    globalThis.fetch = nativeFetch;
    live.stop();
  }
});

test('LiveKit keeps a slower WebRTC handshake instead of abandoning it at eight seconds', async () => {
  const { live } = fixture();
  const nativeFetch = globalThis.fetch;
  const nativeSetTimeout = globalThis.setTimeout;
  const nativeClient = window.LivekitClient;
  const publishedTracks = [];
  let fallback = false;
  class Room {
    state = 'connected';
    localParticipant = {
      async publishTrack(track) { publishedTracks.push(track); },
      async setMicrophoneEnabled() {},
    };
    on() {}
    async connect() {
      await new Promise(resolve => nativeSetTimeout(resolve, 15));
    }
    async disconnect() {}
  }
  window.LivekitClient = {
    Room,
    RoomEvent: {
      Connected: 'connected', TrackSubscribed: 'trackSubscribed', TrackUnsubscribed: 'trackUnsubscribed',
      DataReceived: 'dataReceived', Disconnected: 'disconnected',
    },
    Track: { Kind: { Audio: 'audio' }, Source: { Microphone: 'microphone' } },
  };
  globalThis.setTimeout = (callback, delay, ...args) => nativeSetTimeout(
    callback,
    delay === 8000 ? 8 : delay === 20000 ? 30 : delay,
    ...args,
  );
  globalThis.fetch = async (_url, options = {}) => options.method === 'POST'
    ? { ok: true, json: async () => ({ url: 'wss://livekit.example', token: 'token', session_id: 's1', conversation_id: 21 }) }
    : { ok: true, json: async () => ({ status: 'connected', message: 'Mira verbunden' }) };
  live.transport = 'livekit';
  live.generation = 7;
  live.connecting = true;
  live.abort = new AbortController();
  const microphoneTrack = { enabled: true, stop() {} };
  live.microphone = { getAudioTracks: () => [microphoneTrack], getTracks: () => [microphoneTrack] };
  live.connectLiveSocket = async () => { fallback = true; };
  try {
    await live.connectLiveKit('free_conversation', 7);
    assert.deepEqual(publishedTracks, [microphoneTrack]);
    assert.equal(fallback, false);
    assert.equal(live.active, true);
  } finally {
    globalThis.fetch = nativeFetch;
    globalThis.setTimeout = nativeSetTimeout;
    window.LivekitClient = nativeClient;
    live.stop();
  }
});

test('a just-created LiveKit conversation starts fresh if the client falls back to Pipecat', async () => {
  const { live, app } = fixture();
  const nativeWebSocket = globalThis.WebSocket;
  const nativeLocation = globalThis.location;
  const sockets = [];
  class FakeWebSocket {
    static OPEN = 1;
    readyState = 0;
    sent = [];
    constructor(url) { this.url = url; sockets.push(this); }
    send(value) { this.sent.push(value); }
    close() {}
  }
  globalThis.WebSocket = FakeWebSocket;
  globalThis.location = { protocol: 'http:', host: 'localhost' };
  app.currentConversationId = 21;
  live.capture = { disconnect() {} };
  live.captureContext = { sampleRate: 16000, close: async () => {} };
  live.abort = new AbortController();
  live.livekitFallbackFreshConversation = true;
  try {
    await live.connectLiveSocket('livekit', 'free_conversation', live.generation);
    sockets[0].onopen();
    const start = JSON.parse(sockets[0].sent[0]);
    assert.equal(start.conversation_id, 21);
    assert.equal(start.resume_session, false);
    live.stop();

    const resumed = fixture();
    resumed.live.capture = { disconnect() {} };
    resumed.live.captureContext = { sampleRate: 16000, close: async () => {} };
    resumed.live.abort = new AbortController();
    resumed.app.currentConversationId = 22;
    await resumed.live.connectLiveSocket('pipecat', 'free_conversation', resumed.live.generation);
    sockets[1].onopen();
    assert.equal(JSON.parse(sockets[1].sent[0]).resume_session, true);
    resumed.live.stop();
  } finally {
    globalThis.WebSocket = nativeWebSocket;
    if (nativeLocation === undefined) delete globalThis.location;
    else globalThis.location = nativeLocation;
  }
});

test('LiveKit agent startup failure is surfaced for a clean Pipecat fallback', async () => {
  const { live } = fixture();
  const nativeFetch = globalThis.fetch;
  const nativeClient = window.LivekitClient;
  const fallbackCalls = [];
  class Room {
    state = 'disconnected';
    handlers = new Map();
    localParticipant = {};
    on(name, handler) { this.handlers.set(name, handler); }
    async connect() { throw new Error('signal connection refused'); }
    async disconnect() { this.handlers.get('disconnected')?.(); }
  }
  window.LivekitClient = {
    Room,
    RoomEvent: {
      Connected: 'connected', TrackSubscribed: 'trackSubscribed', TrackUnsubscribed: 'trackUnsubscribed',
      DataReceived: 'dataReceived', Disconnected: 'disconnected',
    },
    Track: { Kind: { Audio: 'audio' }, Source: { Microphone: 'microphone' } },
  };
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => ({ url: 'wss://livekit.example', token: 'test-token', session_id: 'test-session' }),
  });
  live.transport = 'livekit';
  live.generation = 7;
  live.connecting = true;
  live.abort = new AbortController();
  live.connectLiveSocket = async endpoint => fallbackCalls.push(endpoint);
  try {
    await live.connectLiveKit('free_conversation', 7);
    assert.deepEqual(fallbackCalls, ['livekit']);
    assert.equal(live.generation, 7, 'the intentional room disconnect must not cancel the fallback');
    assert.match(live.livekitFallbackReason, /Pipecat-Verbindung/);
  } finally {
    globalThis.fetch = nativeFetch;
    window.LivekitClient = nativeClient;
    live.stop();
  }
});

test('an established LiveKit call resumes through Pipecat after the room disconnects', async () => {
  const { live } = fixture();
  const nativeFetch = globalThis.fetch;
  const nativeClient = window.LivekitClient;
  const fallbackCalls = [];
  class Room {
    state = 'connected';
    handlers = new Map();
    localParticipant = { async publishTrack() {}, async setMicrophoneEnabled() {} };
    constructor() { Room.instance = this; }
    on(name, handler) { this.handlers.set(name, handler); }
    async connect() {}
    async disconnect() { this.handlers.get('disconnected')?.(); }
  }
  window.LivekitClient = {
    Room,
    RoomEvent: {
      Connected: 'connected', ConnectionStateChanged: 'connectionStateChanged',
      TrackSubscribed: 'trackSubscribed', TrackUnsubscribed: 'trackUnsubscribed',
      DataReceived: 'dataReceived', Disconnected: 'disconnected',
    },
    Track: { Kind: { Audio: 'audio' }, Source: { Microphone: 'microphone' } },
  };
  globalThis.fetch = async (_url, options = {}) => options.method === 'POST'
    ? { ok: true, json: async () => ({ url: 'wss://livekit.example', token: 'token', session_id: 's1', conversation_id: 21 }) }
    : { ok: true, json: async () => ({ status: 'connected', message: 'Mira verbunden' }) };
  live.transport = 'livekit';
  live.generation = 12;
  live.connecting = true;
  live.abort = new AbortController();
  live.microphone = { getAudioTracks: () => [{ enabled: true }], getTracks: () => [] };
  live.connectLiveSocket = async endpoint => { fallbackCalls.push(endpoint); };
  try {
    await live.connectLiveKit('free_conversation', 12);
    assert.equal(live.active, true);
    assert.equal(live.hasConnected, true);
    assert.equal(live.livekitRoom, Room.instance);
    Room.instance.handlers.get('disconnected')();
    assert.deepEqual(fallbackCalls, ['livekit']);
    assert.equal(live.livekitRoom, null);
    assert.match(live.livekitFallbackReason, /setzt das Gespräch über Pipecat fort/);
    assert.match(element('live-status').textContent, /LiveKit getrennt/);
  } finally {
    globalThis.fetch = nativeFetch;
    window.LivekitClient = nativeClient;
    live.stop();
  }
});

test('a server-ended call stops without reconnecting and explains why', () => {
  const { live } = fixture();
  const track = { enabled: true, stop() {} };
  live.transport = 'pipecat';
  live.hasConnected = true;
  live.microphone = { getAudioTracks: () => [track], getTracks: () => [track] };
  live.handlePipecatSocketFailure = () => { throw Error('A server-ended call must not reconnect'); };

  live.handleOpenRouterEvent({ type: 'session_idle_warning', seconds_left: 30 });
  assert.match(element('live-detail').textContent, /Bist du noch da\? .* 30 Sekunden/);

  const generation = live.generation;
  live.handleOpenRouterEvent({ type: 'session_ended', reason: 'idle', message: 'Nach 3 Minuten ohne Sprechen beendet.' });
  assert.equal(live.active, false);
  assert.equal(live.reconnecting, false);
  assert.ok(live.generation > generation, 'late socket events from the ended call are ignored');
  assert.equal(element('live-detail').textContent, 'Nach 3 Minuten ohne Sprechen beendet.');
});

test('the session backstop follows the server limit and restarts on the next call', () => {
  const { live } = fixture();
  const timers = [];
  const nativeTimeout = globalThis.setTimeout;
  const nativeInterval = globalThis.setInterval;
  globalThis.setTimeout = (callback, delay) => { timers.push({ callback, delay }); return timers.length; };
  globalThis.setInterval = () => 0;
  live.muteButton = element('live-mute');
  live.interruptButton = element('live-interrupt');
  live.button = element('live-button');
  live.detail = element('live-detail');
  try {
    live.ready({ type: 'ready', call_limits: { idle_timeout_secs: 180, max_duration_secs: 600 } });
    const backstop = timers.find(timer => timer.delay === 605000);
    assert.ok(backstop, 'backstop fires just after the 10-minute server limit');
    live.stop();
    assert.equal(live.sessionTimer, null);

    live.ready({ type: 'ready' });
    assert.ok(timers.some(timer => timer.delay === 30 * 60 * 1000 + 5000), 'a second call gets its own backstop');
  } finally {
    globalThis.setTimeout = nativeTimeout;
    globalThis.setInterval = nativeInterval;
    live.stop();
  }
});

test('a learner correction reaches the Tafel even after a newer turn began', () => {
  const { live, app } = fixture();
  const received = [];
  app.handleLearnerCorrection = (correction, options) => received.push({ correction, options });
  const row = { id: 'row-3' };
  live.transport = 'pipecat';
  live.rows.set('user-3', { element: row });
  live.turnId = 4; // the learner already started the next sentence

  live.handleOpenRouterEvent({
    type: 'learner_correction', turn_id: 3,
    correction: { id: 'learner-correction-s-3', fixes: [{ wrong: 'gehen', right: 'gehe' }] },
  });

  assert.equal(received.length, 1);
  assert.equal(received[0].correction.id, 'learner-correction-s-3');
  assert.equal(received[0].options.row, row);
  live.stop();
});
