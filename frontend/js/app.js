/**
 * Mira AI German Teacher - Application Controller
 * Orchestrates:
 * - Voice-only Mira presence and German speech
 * - Push-to-Talk Speech Recognition & TTS
 * - Conversation & Roleplay with 3 Correction Modes
 * - Structured B1 Berlin Housing Lesson with 3-Step Hint Ladder
 * - SM-2 Spaced Repetition Mistake Notebook
 * - DSGVO Profile Export & Reset
 */

import { MiraVoicePresence } from './voice-presence.js';
import { MiraSpeechService } from './speech.js';
import { MiraLiveConversation } from './live-conversation.js';
import { MiraB1ExamController } from './b1-exam.js';
import { MiraSatzmaschine } from './satzmaschine.js';
import { MiraMockExam } from './mock-exam.js';
import { escapeHTML } from './shared/html.js';
import { adoptAccountStorage, loadAccount, redirectOn401 } from './shared/account.js';
import { installMethods } from './shared/methods.js';
import { navigation } from './app/navigation.js';
import { liveTafel } from './app/live-tafel.js';
import { scenarios } from './app/scenarios.js';
import { chat } from './app/chat.js';
import { chatMessages } from './app/chat-messages.js';
import { chatHistory } from './app/chat-history.js';
import { lesson } from './app/lesson.js';
import { review } from './app/review.js';
import { settings } from './app/settings.js';
import { theme } from './app/theme.js';
import { account } from './app/account.js';

class MiraApp {
  constructor() {
    this.voice = new MiraVoicePresence();
    this.speech = new MiraSpeechService(this.voice);

    // State
    this.correctionMode = localStorage.getItem('mira_conversation_mode') === 'guided_practice'
      ? 'guided_practice' : 'conversation';
    this.currentScenarioId = 'flat_hunting';
    // 'B1' or 'B2': the exam the whole app trains for (header switch, stored on the server).
    this.examLevel = 'B1';
    this.cefrLevel = 'A2';
    // This page load is one Tafel session: everything it puts on the Tafel is kept
    // together, and a refresh starts a new one (earlier sessions stay viewable).
    this.tafelSessionId = window.createTafelSessionId?.()
      || `tafel-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    // Settings → Lernprofil, stored on the server (GET/POST /api/mira/profile).
    this.learnerName = '';
    this.nativeLanguage = 'pa';
    this.explanationLanguage = 'en';
    this.explanationLanguageOptions = [];
    this.scenarios = [];
    this.currentScenarioCategory = 'all';
    this.whiteboard = null;
    this.chatHistory = [];
    this.currentConversationId = null;
    this.savedConversations = [];
    this.currentLesson = null;
    this.currentExerciseIndex = 0;
    this.currentHintStep = 0; // 0, 1, 2, 3
    this.dueCards = [];
    this.currentCardIndex = 0;
    this.selectedExerciseOption = null;

    // Elements
    this.chatHistoryEl = document.getElementById('chat-history');
    this.chatInput = document.getElementById('chat-input');
    this.btnSend = document.getElementById('btn-send');
    this.btnStop = document.getElementById('btn-stop-speech');
    this.btnReplay = document.getElementById('btn-replay-speech');

    // Hint Ladder Elements
    this.btnRequestHint = document.getElementById('btn-request-hint');
    this.hintLadderBox = document.getElementById('hint-ladder-box');
    this.hintLevelSpan = document.getElementById('hint-current-level');
    this.hintStep1 = document.getElementById('hint-step-1');
    this.hintStep1Text = document.getElementById('hint-step-1-text');
    this.hintStep2 = document.getElementById('hint-step-2');
    this.hintStep2Text = document.getElementById('hint-step-2-text');
    this.hintStep3 = document.getElementById('hint-step-3');
    this.hintStep3Text = document.getElementById('hint-step-3-text');

    // Flashcard Elements
    this.flashcardStage = document.getElementById('flashcard-stage');
    this.cardCategory = document.getElementById('card-category');
    this.cardFrontPrompt = document.getElementById('card-front-prompt');
    this.cardBackAnswer = document.getElementById('card-back-answer');
    this.cardBackExplanation = document.getElementById('card-back-explanation');
    this.srsDueCount = document.getElementById('srs-due-count');
  }

  async init() {
    console.log("[MiraApp] Initializing Mira AI Teacher application...");
    this.bindNavigation();
    this.bindChatEvents();
    this.bindLessonEvents();
    this.bindSRSEvents();
    this.bindSettingsEvents();
    this.bindThemeEvents();
    this.bindAccountEvents();
    this.renderAccount();
    this.bindExamLevelEvents();
    // The exam module, scenarios and lesson all follow the stored level, and every
    // greeting uses the learner's name: load both first.
    await Promise.allSettled([this.loadExamLevel(), this.loadProfileData()]);
    this.live = new MiraLiveConversation(this);
    this.exam = new MiraB1ExamController(this);
    // Satzmaschine: no network until the learner analyses a text (samples are built in).
    try {
      this.satzmaschine = new MiraSatzmaschine(document.getElementById('satzmaschine'));
      this.satzmaschine.init();
    } catch (err) {
      console.warn('[MiraApp] Satzmaschine initialization failed:', err);
    }
    // Modelltest: no network until its tab opens.
    try {
      this.mockExam = new MiraMockExam(document.getElementById('mock-exam'), { level: this.examLevel });
      this.mockExam.init();
    } catch (err) {
      console.warn('[MiraApp] Modelltest initialization failed:', err);
    }
    await this.exam.init();

    // Initialize Miro-style interactive whiteboard
    if (window.MiraWhiteboard) {
      try {
        this.whiteboard = new window.MiraWhiteboard('whiteboard-canvas-container', { sessionId: this.tafelSessionId });
        window.miraWhiteboard = this.whiteboard;
      } catch (err) {
        console.warn("[MiraApp] Whiteboard initialization failed:", err);
      }
    }

    this.bindScenarioEvents();
    this.bindWhiteboardEvents();
    // Corrections of the learner's sentences received in this page (id → correction).
    this.tafelCorrections = new Map();
    this.unseenTafelIds = new Set();
    this.pendingTafelFocusId = null;
    this.bindLiveTafelEvents();

    // Wire speech recognition confirmed text to chat send
    this.speech.onTranscriptConfirmed = (text) => {
      this.handleUserMessage(text);
    };

    // A refresh also ends a running B1 round (and starts a new Tafel session), and leaves a
    // timed Modelltest (its clock keeps running): ask first.
    window.addEventListener('beforeunload', (event) => {
      if (!this.exam?.isExamRunning && !this.mockExam?.isRunning) return;
      event.preventDefault();
      event.returnValue = '';
    });

    // Resume one lightweight output context on the first user gesture. Later
    // teacher feedback can then speak even when it starts after a timed session.
    document.addEventListener('pointerdown', () => {
      void this.voice.resumeAudio().catch(error => console.warn('[MiraVoice] Audio setup failed:', error));
    }, { once: true, capture: true });
    await this.voice.init();

    // Load active scenario, initial lesson, SRS data, and profile
    await this.loadActiveScenario();
    await Promise.allSettled([
      this.loadLesson(),
      this.loadSRSData(),
      this.initializeMiraHistory(),
    ]);
  }

  // The learner's name for greetings; "du" reads naturally where no name is set.
  displayName() {
    return this.learnerName || 'du';
  }

  escapeHtml(str) {
    return escapeHTML(str);
  }
}

installMethods(MiraApp, navigation, liveTafel, scenarios, chat, chatMessages, chatHistory, lesson, review, settings, theme, account);

// Instantiate on DOM load, once the login is confirmed: the controllers read this
// account's browser cache in their constructors.
document.addEventListener('DOMContentLoaded', async () => {
  let current;
  try {
    current = await loadAccount();
  } catch (err) {
    console.warn('[MiraApp] Could not check the login:', err);
  }
  if (current === null) return; // the login page is opening
  if (current) adoptAccountStorage(current.id);
  redirectOn401();
  window.miraApp = new MiraApp();
  window.miraApp.account = current || null;
  window.miraApp.init();
});
