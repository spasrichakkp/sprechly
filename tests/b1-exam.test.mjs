import test from 'node:test';
import assert from 'node:assert/strict';
import { MiraB1ExamController } from '../frontend/js/b1-exam.js';

const mockElements = new Map();
function mockElement(id) {
  if (!mockElements.has(id)) {
    mockElements.set(id, {
      id,
      dataset: {},
      style: { display: '', width: '' },
      classList: {
        classes: new Set(),
        add(c) { this.classes.add(c); },
        remove(c) { this.classes.delete(c); },
        toggle(c, val) { if (val) this.classes.add(c); else this.classes.delete(c); },
        contains(c) { return this.classes.has(c); }
      },
      textContent: '',
      innerHTML: '',
      disabled: false,
      setAttribute() {},
      addEventListener() {},
      scrollIntoView() {},
      scrollTop: 0,
      scrollHeight: 100,
      querySelectorAll: () => []
    });
  }
  return mockElements.get(id);
}

globalThis.document = {
  getElementById: mockElement,
  querySelectorAll: () => [],
  body: {classList: {add(){},remove(){}}}
};
globalThis.window = {
  addEventListener() {},
  confirm: () => true,
  alert: () => {}
};
globalThis.location = { protocol: 'http:', host: '127.0.0.1:8000' };
globalThis.fetch = async (url) => {
  if (url.includes('/topics')) {
    return {
      ok: true,
      json: async () => ({
        "1": { duration_seconds: 120, title: "Teil 1: Kontaktaufnahme" },
        "2": { duration_seconds: 300, title: "Teil 2: Thema diskutieren" },
        "3": { duration_seconds: 360, title: "Teil 3: Gemeinsam planen" }
      })
    };
  }
  return { ok: true, json: async () => ({ total_score: 65, passed: true }) };
};

function createExamFixture() {
  const app = {
    voice: { setState() {}, speak() {} },
    speech: {
      neuralVoice: 'de-DE-SeraphinaMultilingualNeural',
      calculateTtsParams: () => ({ rateParam: '+0%', volumeParam: '+25%', pitchParam: '+0Hz' }),
      stopListening(){}, stopSpeaking(){},
    },
    live: {stop(){}}
  };
  const exam = new MiraB1ExamController(app);
  return { exam, app };
}

test('MiraB1ExamController initializes with Teil 1 (120s) and Partner Mode', async () => {
  const { exam } = createExamFixture();
  await exam.init();

  assert.equal(exam.activeTeil, 1);
  assert.equal(exam.activeMode, 'partner');
  assert.equal(exam.timerTotal, 120);
  assert.equal(exam.timerRemaining, 120);
});

test('Switching Teil updates duration to 300s for Teil 2 and 360s for Teil 3', async () => {
  const { exam } = createExamFixture();
  await exam.init();

  exam.switchTeil(2);
  assert.equal(exam.activeTeil, 2);
  assert.equal(exam.timerTotal, 300);
  assert.equal(exam.timerRemaining, 300);

  exam.switchTeil(3);
  assert.equal(exam.activeTeil, 3);
  assert.equal(exam.timerTotal, 360);
  assert.equal(exam.timerRemaining, 360);
});

test('Mode toggle switches between partner and teacher cleanly', async () => {
  const { exam } = createExamFixture();
  await exam.init();

  exam.setMode('teacher');
  assert.equal(exam.activeMode, 'teacher');

  exam.setMode('partner');
  assert.equal(exam.activeMode, 'partner');
});

test('Training time expiry mutes immediately, drains the final transcript, then evaluates', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.setMode('teacher');
  let stopped = false;
  let evaluationOptions = null;
  exam.stopExam = () => { stopped = true; };
  exam.evaluateExam = options => { evaluationOptions = options; };

  exam.handleTimeExpired();

  assert.equal(stopped, false);
  assert.equal(exam.timerClosingInput, true);
  assert.equal(exam.timerDrainPending, true);
  clearTimeout(exam.timerDrainTimeout);
  exam.finishTimedTraining();
  assert.equal(stopped, true);
  assert.deepEqual(evaluationOptions, { automatic: true });
  assert.equal(exam.timerExpired, true);
});

test('Post-practice spoken feedback uses the German audio speech service', async () => {
  const { exam, app } = createExamFixture();
  exam.activeTranscript.push({ role: 'user', content: 'Ich komme aus Indien.' });
  exam.renderScorecard = () => {};
  let spokenText = '';
  let avatarOnlySpeech = false;
  app.speech.speakGerman = text => { spokenText = text; return Promise.resolve(); };
  app.voice.speak = () => { avatarOnlySpeech = true; };

  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ spoken_summary_de: 'Dein Satz war klar.' }) });
  try {
    await exam.evaluateExam();
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(spokenText, 'Dein Satz war klar.');
  assert.equal(avatarOnlySpeech, false);
});

test('Scorecard displays the sequenced next-practice plan safely', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.renderScorecard({
    teil: 3,
    topic_title: 'Gemeinsam planen',
    total_score: 48,
    max_score: 75,
    percentage: 64,
    passed: false,
    grade_label: 'Gute Grundlage',
    criteria_scores: [],
    strengths: [],
    corrections: [],
    recommended_redemittel: [],
    next_session_plan: [
      'Deutschstart mit fünf kurzen Sätzen.',
      '<script>alert(1)</script>'
    ]
  });

  const html = mockElement('exam-scorecard-section').innerHTML;
  assert.match(html, /Dein nächster Übungsschritt/);
  assert.match(html, /Deutschstart mit fünf kurzen Sätzen/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
});

test('B1 correction card opens the learner sentence and Mira correction on the Tafel', async () => {
  const { exam, app } = createExamFixture();
  await exam.init();
  const button = {
    dataset: { showExamCorrection: '0' },
    addEventListener(_event, handler) { this.click = handler; }
  };
  exam.scorecardContainer.querySelectorAll = selector =>
    selector === '[data-show-exam-correction]' ? [button] : [];
  let shownCorrection = null;
  app.showCorrectionOnTafel = correction => { shownCorrection = correction; };

  exam.renderScorecard({
    teil: 2,
    topic_title: 'Über ein Thema sprechen',
    total_score: 48,
    percentage: 64,
    passed: false,
    grade_label: 'Gute Grundlage',
    criteria_scores: [],
    strengths: [],
    corrections: [{
      original_text: 'Gestern ich habe eingekauft.',
      corrected_example: 'Gestern habe ich eingekauft.',
      error_category: 'Wortstellung',
      explanation: 'Das finite Verb steht im Hauptsatz auf Position 2.'
    }],
    recommended_redemittel: []
  });

  assert.match(exam.scorecardContainer.innerHTML, /Satz an der Tafel ansehen/);
  button.click();
  assert.equal(shownCorrection.original_text, 'Gestern ich habe eingekauft.');
  assert.equal(shownCorrection.corrected_text, 'Gestern habe ich eingekauft.');
  assert.equal(shownCorrection.source, 'Prüfungstraining · Teil 2');
});

test('Scorecard requires evidence for mastery and offers a focused spoken drill', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.renderScorecard({
    teil: 1, topic_title: 'Kontaktaufnahme', total_score: 48, max_score: 75,
    percentage: 64, passed: false, grade_label: 'Gute Grundlage',
    criteria_scores: [], strengths: [], corrections: [], recommended_redemittel: [],
    learning_targets: [{
      id: 19, original_text: 'Ich wohne seit zwei Monate hier.',
      corrected_text: 'Ich wohne seit zwei Monaten hier.',
      category: 'Dativ Plural', reason: 'seit verlangt hier den Dativ.',
      mastery_stage: 'unstable', correct_uses: 1, consecutive_correct: 0,
      transfer_topics: ['Arbeit'], coached_sessions: 2,
      next_step: 'Verwende das Muster in einem neuen Satz.'
    }]
  });

  const html = mockElement('exam-scorecard-section').innerHTML;
  assert.match(html, /Noch unsicher/);
  assert.match(html, /2 begleitete Korrekturtraining-Sitzung/);
  assert.match(html, /data-coach-target="19"/);
  assert.match(html, /Jetzt mit Mira üben/);
  assert.doesNotMatch(html, /Ich kann das jetzt ohne Hilfe/);
  assert.doesNotMatch(html, /data-master-target/);
});

test('Exam evaluation scopes to the current attempt and labels coached turns', async () => {
  const { exam, app } = createExamFixture();
  exam.activeTranscript.push(
    { role: 'user', content: 'Alter Versuch.', turn_index: 1 },
    { role: 'user', content: 'Mein freier Satz.', turn_index: 2 },
    { role: 'user', content: 'Begleitete Wiederholung.', turn_index: 3, coached: true }
  );
  exam.sessionTranscriptStartIndex = 1;
  exam.renderScorecard = () => {};
  app.speech.speakGerman = () => Promise.resolve();
  const nativeFetch = globalThis.fetch;
  let sent;
  globalThis.fetch = async (_url, options) => {
    sent = JSON.parse(options.body);
    return { ok: true, json: async () => ({ spoken_summary_de: '', learning_targets: [] }) };
  };
  try {
    await exam.evaluateExam();
  } finally {
    globalThis.fetch = nativeFetch;
  }
  assert.deepEqual(sent.transcript.map(turn => turn.content), [
    'Mein freier Satz.', 'Begleitete Wiederholung.'
  ]);
  assert.equal(sent.transcript[1].coached, true);
});

test('Transcript aggregation records user and teacher turns', async () => {
  const { exam } = createExamFixture();
  await exam.init();

  exam.appendTranscript('teacher', 'Hallo Sahil!');
  exam.appendTranscript('teacher', ' Wie geht es dir?');
  assert.equal(exam.transcriptTurns.length, 1);
  assert.equal(exam.transcriptTurns[0].content, 'Hallo Sahil! Wie geht es dir?');

  exam.appendTranscript('user', 'Mir geht es gut.');
  assert.equal(exam.transcriptTurns.length, 2);
  assert.equal(exam.transcriptTurns[1].role, 'user');
});
test('A new practice session starts a fresh transcript turn after older saved turns',()=>{
  const {exam}=createExamFixture();
  exam.transcriptTurnsByTeil[1]=[{role:'teacher',content:'Older attempt.'}];
  exam.forceNewTranscriptTurn=true;
  exam.appendTranscript('teacher','New attempt opener.');
  assert.equal(exam.transcriptTurns.length,2);
  assert.equal(exam.transcriptTurns[0].content,'Older attempt.');
  assert.equal(exam.transcriptTurns[1].content,'New attempt opener.');
});

test('B1 practice rounds are saved separately and reconnect context excludes earlier rounds', () => {
  const previousStorage = globalThis.localStorage;
  const data = new Map();
  globalThis.localStorage = {
    getItem: key => data.has(key) ? data.get(key) : null,
    setItem: (key, value) => data.set(key, String(value))
  };
  try {
    const { exam } = createExamFixture();
    exam.createPracticeSession();
    exam.appendTranscript('teacher', 'Willkommen zur ersten Runde.');
    exam.appendTranscript('user', 'Ich heiße Sahil.');
    exam.currentSession.status = 'ended';

    const firstRound = exam.currentSession;
    exam.createPracticeSession();
    exam.appendTranscript('teacher', 'Beginnen wir mit einem neuen Gespräch.');
    exam.appendTranscript('user', 'Heute möchte ich über meine Arbeit sprechen.');

    assert.equal(exam.practiceRoundCount, 2);
    assert.equal(firstRound.turns.length, 2);
    assert.equal(exam.currentSession.turns.length, 2);
    assert.deepEqual(exam.getRecentSessionHistory(), [
      { role: 'assistant', content: 'Beginnen wir mit einem neuen Gespräch.' },
      { role: 'user', content: 'Heute möchte ich über meine Arbeit sprechen.' }
    ]);

    const restored = new MiraB1ExamController({});
    assert.equal(restored.practiceRoundCount, 2);
    assert.equal(restored.currentSession, null);
    assert.deepEqual(restored.getVisibleTranscript(), []);
    assert.equal(restored.practiceSessions[0].turns[0].content, 'Willkommen zur ersten Runde.');
  } finally {
    if (previousStorage === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = previousStorage;
  }
});

test('B1 legacy transcript is kept as history while the live panel starts empty', () => {
  const previousStorage = globalThis.localStorage;
  const data = new Map([['mira_b1_exam_transcripts', JSON.stringify({
    1: [{ role: 'user', content: 'Alter gespeicherter Satz.', timestamp: '2026-01-01T10:00:00.000Z' }],
    2: [], 3: []
  })]]);
  globalThis.localStorage = {
    getItem: key => data.has(key) ? data.get(key) : null,
    setItem: (key, value) => data.set(key, String(value))
  };
  try {
    const { exam } = createExamFixture();
    assert.equal(exam.practiceRoundCount, 0);
    assert.equal(exam.practiceSessions.length, 1);
    assert.equal(exam.practiceSessions[0].legacy, true);
    assert.deepEqual(exam.getVisibleTranscript(), []);

    exam.createPracticeSession();
    assert.equal(exam.practiceRoundCount, 1);
    assert.deepEqual(exam.getVisibleTranscript(), []);
    assert.equal(exam.practiceSessions[0].turns[0].content, 'Alter gespeicherter Satz.');
  } finally {
    if (previousStorage === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = previousStorage;
  }
});

test('B1 history lists saved rounds and can reopen a prior round in read-only view', async () => {
  const { exam } = createExamFixture();
  exam.bindDomElements();
  exam.practiceSessions = [{
    id: 'round-two', roundNumber: 2, teil: 2, mode: 'teacher',
    topicTitle: 'Umwelt und Verkehr', startedAt: '2026-09-20T09:30:00.000Z',
    status: 'ended', legacy: false,
    turns: [{ role: 'user', content: 'Ich fahre oft mit dem Bus.' }]
  }];
  const nativeFetch = globalThis.fetch;
  globalThis.fetch = async () => ({ ok: true, json: async () => [] });
  try {
    await exam.loadAndRenderHistory();
  } finally {
    globalThis.fetch = nativeFetch;
  }

  assert.match(exam.historyContainer.innerHTML, /1 gestartete Runde/);
  assert.match(exam.historyContainer.innerHTML, /Runde 2 · Teil 2/);
  exam.openPracticeSession('round-two');
  assert.equal(exam.activeTeil, 2);
  assert.equal(exam.getVisibleTranscript()[0].content, 'Ich fahre oft mit dem Bus.');
  assert.match(mockElement('exam-transcript-part-tag').textContent, /Runde 2/);
});

globalThis.WebSocket = class {
  static OPEN = 1;
  constructor(url) { this.url=url; this.readyState=1; this.sent=[]; this.bufferedAmount=0; }
  send(value) {this.sent.push(value)}
  close() {this.closed=true}
};
function fixture() {const {exam}=createExamFixture();exam.bindDomElements();exam.ifRenderTranscript=()=>{};return exam;}
test('B1 opens Pipecat with exam context and ignores callbacks after stop',()=>{
  const exam=fixture();exam.audioContext={sampleRate:48000,close:async()=>{}};exam.isExamRunning=true;
  exam.connectWebSocket(exam.generation);const socket=exam.socket;socket.onopen();
  assert.match(socket.url,/\/pipecat$/);
  const start=JSON.parse(socket.sent[0]);assert.equal(start.exam_mode,'partner');assert.equal(start.exam_teil,1);assert.equal(start.pace,'patient');
  assert.equal(start.tts_voice,'de-DE-SeraphinaMultilingualNeural');
  assert.equal(start.tts_volume,'+25%');
  exam.stopExam();socket.onmessage({data:JSON.stringify({type:'ready'})});
  assert.equal(exam.connected,false);assert.equal(exam.timerInterval,null);
});
test('B1 focused correction drill starts teacher mode without an exam timer',()=>{
  const exam=fixture();exam.audioContext={sampleRate:48000,close:async()=>{}};exam.isExamRunning=true;
  exam.isTargetCoaching=true;exam.coachingTarget={
    id:19,original_text:'seit zwei Monate',corrected_text:'seit zwei Monaten',
    category:'Dativ Plural',reason:'seit verlangt hier den Dativ.'
  };
  exam.connectWebSocket(exam.generation);const socket=exam.socket;socket.onopen();
  const start=JSON.parse(socket.sent[0]);
  assert.equal(start.exam_mode,'teacher');
  assert.equal(start.exam_topic,'Gezieltes Korrekturtraining');
  assert.equal(start.who_starts,'mira');
  assert.deepEqual(start.guided_target,{
    id:19,previous_form:'seit zwei Monate',target_form:'seit zwei Monaten',
    focus:'Dativ Plural',reason:'seit verlangt hier den Dativ.'
  });
  exam.handleLiveEvent({type:'ready'});
  assert.equal(exam.timerInterval,null);
  exam.appendTranscript('user','Ich wohne hier seit zwei Monaten.');
  assert.equal(exam.activeTranscript.at(-1).coached,true);
  exam.coachedPracticeSaved=true;
  exam.stopExam();
});
test('B1 reconnection resumes only the current exam transcript and turn sequence',()=>{
  const exam=fixture();exam.audioContext={sampleRate:48000,close:async()=>{}};exam.isExamRunning=true;
  exam.hasConnected=true;exam.currentTurnId=8;exam.sessionTranscriptStartIndex=1;
  exam.activeTranscript.push(
    {role:'teacher',content:'Earlier practice transcript.'},
    {role:'user',content:'Ich wohne in Dresden.'},
    {role:'teacher',content:'Was gefällt dir an Dresden?'}
  );
  exam.connectWebSocket(exam.generation);const socket=exam.socket;socket.onopen();
  const start=JSON.parse(socket.sent[0]);
  assert.equal(start.resume_session,true);assert.equal(start.initial_turn_id,8);assert.equal(start.who_starts,'user');
  assert.deepEqual(start.conversation_history,[
    {role:'user',content:'Ich wohne in Dresden.'},
    {role:'assistant',content:'Was gefällt dir an Dresden?'}
  ]);
  exam.stopExam();
});
test('B1 transient Pipecat disconnect preserves practice and schedules bounded recovery',()=>{
  const exam=fixture();const timers=[];const nativeTimeout=globalThis.setTimeout;
  const track={enabled:true,stop(){}};const socket=new WebSocket('');
  exam.generation=4;exam.isExamRunning=true;exam.connected=true;exam.socket=socket;
  exam.microphone={getAudioTracks:()=>[track],getTracks:()=>[track]};
  globalThis.setTimeout=(callback,delay)=>{timers.push({callback,delay});return {timer:timers.length}};
  try {
    exam.handlePipecatSocketFailure(4,socket,'network drop');
    assert.equal(exam.isExamRunning,true);assert.equal(exam.connected,false);assert.equal(exam.reconnecting,true);
    assert.equal(track.enabled,false);assert.equal(exam.reconnectAttempts,1);assert.equal(timers[0].delay,450);
    assert.match(exam.examStatusLabel.textContent,/Wiederherstellung 1 von 3/);
  } finally { globalThis.setTimeout=nativeTimeout;exam.stopExam(); }
});
test('B1 accepts a delayed pong for any outstanding heartbeat',()=>{
  const exam=fixture();exam.pingSequence=8;exam.lastPongSequence=6;exam.lastPongAt=0;
  exam.handleLiveEvent({type:'pong',ping_id:7});
  assert.equal(exam.lastPongSequence,7);
  assert.ok(exam.lastPongAt>0);
});
test('B1 provider errors trigger reconnect recovery instead of ending the exam',()=>{
  const exam=fixture();exam.generation=5;exam.isExamRunning=true;exam.socket=new WebSocket('');
  let recovery=null;
  exam.handlePipecatSocketFailure=(...args)=>{recovery=args};
  exam.handleLiveEvent({type:'provider_error',message:'Restore voice'});
  assert.equal(recovery[0],5);
  assert.equal(recovery[1],exam.socket);
  assert.equal(recovery[2],'Restore voice');
});
test('B1 reconnects when a live response stops producing audio',()=>{
  const exam=fixture();exam.generation=9;exam.isExamRunning=true;exam.connected=true;exam.socket=new WebSocket('');
  const nativeTimeout=globalThis.setTimeout;const nativeClearTimeout=globalThis.clearTimeout;
  let watchdog=null;let recovery=null;
  globalThis.setTimeout=(callback,delay)=>{watchdog={callback,delay};return 42};
  globalThis.clearTimeout=()=>{};
  exam.handlePipecatSocketFailure=(...args)=>{recovery=args};
  try {
    exam.handleLiveEvent({type:'response_start',turn_id:exam.currentTurnId});
    assert.equal(watchdog.delay,25000);
    watchdog.callback();
    assert.equal(recovery[0],9);
    assert.equal(recovery[1],exam.socket);
    assert.match(recovery[2],/Sprachausgabe/);
  } finally {
    globalThis.setTimeout=nativeTimeout;globalThis.clearTimeout=nativeClearTimeout;
  }
});
test('B1 accepts the initial Pipecat opener tagged as turn zero',()=>{
  const exam=fixture();exam.currentTurnId=0;const chunks=[];exam.playPCM=chunk=>chunks.push(chunk);
  exam.handleLiveEvent({type:'response_start',turn_id:0});
  exam.handleLiveEvent({type:'audio',turn_id:0,data:'opening-audio'});
  assert.deepEqual(chunks,['opening-audio']);
});
test('B1 holds microphone input until Mira’s opening audio has finished',()=>{
  const exam=fixture();exam.socket=new WebSocket('');exam.connected=true;exam.awaitingOpening=true;exam.isExamRunning=true;
  let timerStarted=0;exam.startTimer=()=>{timerStarted++};
  const pcm=new Int16Array([25,50]).buffer;
  exam.captureFrame({pcm,rms:0.2});
  assert.deepEqual([...new Int16Array(exam.socket.sent[0])],[0,0]);

  exam.outputDone=true;exam.audioSources.add({});exam.finishPlayback();
  assert.equal(exam.awaitingOpening,true);
  assert.equal(timerStarted,0);
  exam.audioSources.clear();exam.finishPlayback();
  assert.equal(exam.awaitingOpening,false);
  assert.equal(timerStarted,1);
  exam.captureFrame({pcm,rms:0.2});
  assert.deepEqual([...new Int16Array(exam.socket.sent[1])],[25,50]);
});
test('B1 streams silence and muted zero frames; server events own turns',()=>{
  const exam=fixture();exam.socket=new WebSocket('');exam.connected=true;
  const pcm=new Int16Array([10,20]).buffer;
  exam.captureFrame({pcm,rms:0});exam.isMuted=true;exam.captureFrame({pcm,rms:1});
  assert.equal(exam.socket.sent.length,2);assert.deepEqual([...new Int16Array(exam.socket.sent[1])],[0,0]);
  exam.handleLiveEvent({type:'user_speech_start',turn_id:7});assert.equal(exam.currentTurnId,7);
  exam.playPCM=()=>{throw Error('stale audio played')};
  exam.handleLiveEvent({type:'audio',turn_id:6,data:'AAAA'});
  exam.appendTranscript=(role,text)=>{assert.equal(role,'user');assert.equal(text,'Ich wohne in Berlin.')};
  exam.handleLiveEvent({type:'user_speech_stop',turn_id:7,text:'Ich wohne in Berlin.'});
});
test('B1 sends silence during timer drain so Deepgram can finalize the last turn',()=>{
  const exam=fixture();exam.socket=new WebSocket('');exam.connected=true;exam.timerClosingInput=true;
  const pcm=new Int16Array([10,20,30]).buffer;
  exam.captureFrame({pcm,rms:0.2});
  assert.deepEqual([...new Int16Array(exam.socket.sent[0])],[0,0,0]);
});

test('B1 does not save or score a low-confidence transcript turn', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.currentTurnId = 7;
  exam.awaitingTurn = false;

  exam.handleLiveEvent({
    type: 'user_speech_stop',
    turn_id: 7,
    text: '',
    transcription_uncertain: true,
    transcription_confidence: 0.2,
  });

  assert.equal(exam.activeTranscript.filter(turn => turn.role === 'user').length, 0);
  assert.match(exam.examStatusLabel.textContent, /wird nicht bewertet/);
  clearTimeout(exam.responseWatchdogTimer);
});

test('B1 PCM playback keeps replay-level output and buffers short network jitter',()=>{
  const exam=fixture();
  const starts=[];
  const sources=[];
  const destination={};
  const gain={gain:{value:1},connect(target){this.target=target},disconnect(){}};
  exam.audioContext={
    currentTime:5,
    state:'suspended',
    resume(){this.resumeCount=(this.resumeCount||0)+1;this.state='running';return Promise.resolve();},
    destination,
    createBuffer(_channels,count,rate){return {duration:count/rate,getChannelData:()=>new Float32Array(count)}},
    createBufferSource(){
      const source={connect(target){this.target=target},disconnect(){},start(at){starts.push(at)}};
      sources.push(source);
      return source;
    },
    createGain:()=>gain
  };

  exam.playPCM('AAA=');
  assert.equal(exam.audioContext.resumeCount,1);
  assert.equal(gain.gain.value,1.35);
  assert.equal(gain.target,destination);
  assert.equal(sources[0].target,gain);
  assert.ok(starts[0]>=5.149 && starts[0]<=5.151);

  exam.audioContext.currentTime=5.03;
  exam.playPCM('AAA=');
  assert.ok(starts[1]>=starts[0]+1/24000);
  assert.ok(starts[1]<5.18);

  exam.audioContext.currentTime=5.5;
  exam.playPCM('AAA=');
  assert.ok(starts[2]>=5.514 && starts[2]<=5.516);
  exam.disconnectPlaybackBus();
  assert.equal(exam.playbackGain,null);
});

test('stopping while exam microphone permission is pending disposes the late track',async()=>{
  const exam=fixture();let resolveMic,stopped=0;
  globalThis.AudioContext=class{resume=async()=>{};close=async()=>{};};
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{getUserMedia:()=>new Promise(r=>resolveMic=r),enumerateDevices:async()=>[]}}});
  const pending=exam.startExam();await new Promise(r=>setTimeout(r,10));
  exam.stopExam();if(resolveMic)resolveMic({getTracks:()=>[{stop(){stopped++}}]});await pending;
  assert.equal(stopped,1);assert.equal(exam.socket,null);assert.equal(exam.isExamRunning,false);
});


test('B1 empty speech detection returns to listening without awaiting a reply', () => {
  const exam = fixture();
  exam.currentTurnId = 8;
  exam.armResponseWatchdog = () => { throw Error('No response is expected'); };
  exam.appendTranscript = () => { throw Error('Empty speech must not be stored'); };
  exam.handleLiveEvent({ type: 'user_speech_stop', turn_id: 8, text: '', response_expected: false });
  assert.match(exam.examStatusLabel.textContent, /Bitte sprich noch einmal/);
  assert.equal(exam.responseWatchdogTimer, null);
});

test('new review makes original and improved sentences visible without dark inline colors', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.renderScorecard({ teil: 3, topic_title: 'Planen', total_score: 50, percentage: 67,
    grade_label: 'Weiter üben', criteria_scores: [], strengths: [], corrections: [],
    line_by_line: [{ turn_index: 2, spoken_text: 'Was ist unsere Zeitplan?', verdict: 'needs_correction',
      improved_example: 'Wie sieht unser Zeitplan aus?', rubric_note: 'Der Zeitplan: maskulin.' }] });
  const html = exam.scorecardContainer.innerHTML;
  assert.match(html, /So wurde es erkannt/);
  assert.match(html, /Was ist unsere Zeitplan/);
  assert.match(html, /Wie sieht unser Zeitplan aus/);
  assert.match(html, /data-listen-line="0"/);
  assert.match(html, /data-board-line="0"/);
  assert.doesNotMatch(html, /style="[^\"]*(?:color|background)/);
});

test('legacy offline results hide fake scores and validity claims', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.renderScorecard({ teil: 3, topic_title: 'Planen', total_score: 46, percentage: 61,
    grade_label: 'Gute Grundlage', criteria_scores: [{ criterion: 'Grammatik', score: 9, feedback: 'Der Offline-Fallback erkennt nur einige bekannte Fehlermuster.' }],
    line_by_line: [{ turn_index: 2, verdict: 'acceptable_variation', spoken_text: 'Da ist unsere seit', rubric_note: 'Offline-Fallback' }] });
  const html = exam.scorecardContainer.innerHTML;
  assert.match(html, /Auswertung offen/);
  assert.match(html, /Erkannten Text prüfen/);
  assert.doesNotMatch(html, /Gültige Variante|61%|46<small/);
});

test('retrying a historical report evaluates its stored transcript without consuming the active round', async () => {
  const { exam, app } = createExamFixture();
  exam.bindDomElements();
  exam.activeTeil = 1;
  exam.sessionTranscriptStartIndex = 0;
  exam.activeTranscript.push({ role: 'user', content: 'Aktuelle Runde.' });
  exam.renderScorecard = () => {};
  app.speech.speakGerman = async () => {};
  const previousFetch = globalThis.fetch;
  let submitted;
  globalThis.fetch = async (_url, options) => {
    submitted = JSON.parse(options.body);
    return { ok: true, json: async () => ({ attempt_id: 'new-result' }) };
  };
  try {
    await exam.evaluateExam({ sourceReport: { teil: 3, topic_title: 'Abschiedsfeier',
      transcript: [{ role: 'user', content: 'Was ist unser Zeitplan?', turn_index: 4 }] } });
    assert.equal(submitted.teil, 3);
    assert.equal(submitted.topic_title, 'Abschiedsfeier');
    assert.equal(submitted.transcript[0].content, 'Was ist unser Zeitplan?');
    assert.equal(exam.sessionTranscriptStartIndex, 0);
  } finally { globalThis.fetch = previousFetch; }
});

test('Ending a practice session with learner turns automatically publishes evaluation results', async () => {
  const { exam } = createExamFixture();
  exam.bindDomElements();
  exam.isExamRunning = true;
  exam.createPracticeSession();
  exam.currentSession.turns = [
    { role: 'teacher', content: 'Was machst du gerne?' },
    { role: 'user', content: 'Ich gehe täglich ins Fitness Studio.', coached: false, edited: false }
  ];

  let evaluated = false;
  let evaluatedOptions = null;
  exam.evaluateExam = async options => {
    evaluated = true;
    evaluatedOptions = options;
  };

  exam.finishPracticeSession();

  assert.equal(exam.isExamRunning, false);
  assert.equal(evaluated, true);
  assert.deepEqual(evaluatedOptions, { automatic: true });
});

test('Partner mode time expiry drains the final turn and automatically publishes evaluation results', async () => {
  const { exam } = createExamFixture();
  await exam.init();
  exam.setMode('partner');
  let stopped = false;
  let evaluatedOptions = null;
  exam.stopExam = () => { stopped = true; };
  exam.evaluateExam = options => { evaluatedOptions = options; };

  exam.handleTimeExpired();

  assert.equal(stopped, false);
  assert.equal(exam.timerClosingInput, true);
  assert.equal(exam.timerDrainPending, true);
  clearTimeout(exam.timerDrainTimeout);
  exam.finishTimedTraining();
  assert.equal(stopped, true);
  assert.deepEqual(evaluatedOptions, { automatic: true });
  assert.equal(exam.timerExpired, true);
});

test('B1 rounds are saved to the server with the exact transcript the learner saw', async () => {
  const nativeFetch = globalThis.fetch;
  const puts = [];
  globalThis.fetch = async (url, options = {}) => {
    if (options.method === 'PUT') {
      const body = JSON.parse(options.body);
      puts.push({ url, body });
      return { ok: true, json: async () => ({ revision: body.revision, round_number: 7 }) };
    }
    return { ok: true, json: async () => [] };
  };
  try {
    const { exam } = createExamFixture();
    exam.activeTeil = 2;
    exam.createPracticeSession();
    exam.appendTranscript('teacher', 'Was machst du gern?');
    exam.appendTranscript('user', 'Ich lese gern.');
    exam.currentSession.turns[1].content = 'Ich lese sehr gern.';
    exam.currentSession.turns[1].edited = true;
    exam.currentSession.status = 'ended';
    exam.saveTranscriptsToStorage();
    await exam.syncSession(exam.currentSession);

    const last = puts.at(-1);
    assert.match(last.url, /\/api\/mira\/exam\/sessions\/b1-/);
    assert.equal(last.body.teil, 2);
    assert.equal(last.body.status, 'ended');
    assert.deepEqual(last.body.turns.map(t => [t.role, t.content, t.edited]), [
      ['teacher', 'Was machst du gern?', false],
      ['user', 'Ich lese sehr gern.', true]
    ]);
    assert.ok(last.body.revision >= 3);
    assert.equal(exam.currentSession.roundNumber, 7);
    assert.equal(exam.isSessionSynced(exam.currentSession), true);
  } finally {
    globalThis.fetch = nativeFetch;
  }
});

test('B1 history merges server rounds, uploads browser-only rounds once and opens older rounds on demand', async () => {
  const nativeFetch = globalThis.fetch;
  const previousStorage = globalThis.localStorage;
  const data = new Map([['mira_b1_exam_sessions', JSON.stringify([{
    id: 'b1-local', roundNumber: 1, teil: 1, mode: 'partner', topicTitle: 'Kennenlernen',
    startedAt: '2026-09-01T08:00:00.000Z', status: 'ended', legacy: false,
    turns: [{ role: 'user', content: 'Ich heiße Sahil.' }]
  }])]]);
  globalThis.localStorage = { getItem: k => data.get(k) ?? null, setItem: (k, v) => data.set(k, String(v)) };
  const uploaded = [];
  globalThis.fetch = async (url, options = {}) => {
    if (url.includes('/topics')) return { ok: true, json: async () => ({}) };
    if (options.method === 'PUT') {
      uploaded.push(url);
      return { ok: true, json: async () => ({ revision: JSON.parse(options.body).revision, round_number: 1 }) };
    }
    if (url.endsWith('/api/mira/exam/sessions')) {
      return { ok: true, json: async () => [{
        id: 'b1-server', round_number: 2, teil: 3, mode: 'teacher', guided: false, legacy: false,
        topic_id: null, topic_title: 'Feier planen', status: 'evaluated', report_id: 'a1',
        revision: 4, started_at: '2026-09-02T08:00:00', ended_at: null, turn_count: 1
      }] };
    }
    if (url.includes('/api/mira/exam/sessions/b1-server')) {
      return { ok: true, json: async () => ({ turns: [{ role: 'user', content: 'Wir kaufen Kuchen.' }] }) };
    }
    return { ok: true, json: async () => [] };
  };
  try {
    const { exam } = createExamFixture();
    exam.bindDomElements();
    await exam.syncPracticeSessionsWithServer();

    assert.deepEqual(uploaded, ['/api/mira/exam/sessions/b1-local']);
    assert.equal(exam.practiceRoundCount, 2);
    const server = exam.practiceSessions.find(s => s.id === 'b1-server');
    assert.equal(server.turns, null);
    assert.equal(exam.sessionTurnCount(server), 1);

    await exam.openPracticeSession('b1-server');
    assert.equal(exam.activeTeil, 3);
    assert.equal(exam.getVisibleTranscript()[0].content, 'Wir kaufen Kuchen.');

    await exam.syncPracticeSessionsWithServer();
    assert.equal(uploaded.length, 1); // already on the server: not uploaded again
  } finally {
    globalThis.fetch = nativeFetch;
    if (previousStorage === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = previousStorage;
  }
});

test('B1 local cache never stores reports and drops turns of old rounds already on the server', () => {
  const previousStorage = globalThis.localStorage;
  const data = new Map();
  globalThis.localStorage = { getItem: k => data.get(k) ?? null, setItem: (k, v) => data.set(k, String(v)) };
  try {
    const { exam } = createExamFixture();
    exam.practiceSessions = Array.from({ length: 25 }, (_, i) => ({
      id: `r${i}`, teil: 1, startedAt: `2026-09-${String(i + 1).padStart(2, '0')}T08:00:00.000Z`,
      status: 'evaluated', revision: 2, syncedRevision: 2, report: { big: 'x'.repeat(1000) },
      turns: [{ role: 'user', content: `Satz ${i}` }]
    }));
    exam.practiceSessions.push({ id: 'unsynced', teil: 1, startedAt: '2026-08-01T08:00:00.000Z',
      status: 'ended', revision: 3, syncedRevision: 1, turns: [{ role: 'user', content: 'Noch nicht gesendet.' }] });
    exam.writeLocalSessionCache();
    const cached = JSON.parse(data.get('mira_b1_exam_sessions'));

    assert.ok(cached.every(session => !('report' in session)));
    assert.equal(cached.find(s => s.id === 'r24').turns.length, 1);       // recent: kept
    assert.equal(cached.find(s => s.id === 'r0').turns, null);            // old + synced: summary only
    assert.equal(cached.find(s => s.id === 'r0').turnCount, 1);
    assert.equal(cached.find(s => s.id === 'unsynced').turns.length, 1);  // never drop unsent data
  } finally {
    if (previousStorage === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = previousStorage;
  }
});

test('B1 failed saves are marked local-only and retried instead of being dropped', async () => {
  const nativeFetch = globalThis.fetch;
  const nativeSetTimeout = globalThis.setTimeout;
  const scheduled = [];
  globalThis.setTimeout = (fn, ms) => { scheduled.push(ms); return 0; };
  globalThis.fetch = async () => ({ ok: false, status: 503, json: async () => ({}) });
  try {
    const { exam } = createExamFixture();
    exam.practiceSessions = [];
    exam.createPracticeSession();
    exam.appendTranscript('user', 'Hallo.');
    const ok = await exam.syncSession(exam.currentSession);
    assert.equal(ok, false);
    assert.equal(exam.currentSession.syncError, true);
    assert.equal(exam.isSessionSynced(exam.currentSession), false);
    assert.ok(scheduled.includes(2000));
  } finally {
    globalThis.fetch = nativeFetch;
    globalThis.setTimeout = nativeSetTimeout;
  }
});
