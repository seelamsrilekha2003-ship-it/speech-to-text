/**
 * app.js — Live Transcription Page
 *
 * Audio pipeline:
 *   getUserMedia (16kHz stream)
 *   → AudioContext → AudioWorkletNode (pcm-processor)
 *   → 16-bit PCM Int16Array chunks
 *   → WebSocket binary frames → FastAPI backend
 *   → Gemini Live API
 *   → WebSocket JSON events → DOM updates
 */

'use strict';

// ============================================================
// Constants
// ============================================================
const WS_PROTOCOL = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const WS_URL = `${WS_PROTOCOL}//${window.location.host}/ws/transcribe`;
const SAMPLE_RATE = 16000;    // Required by Gemini Live
const CHUNK_INTERVAL_MS = 100; // Send every 100ms
const VISUALIZER_BARS = 20;

// ============================================================
// State
// ============================================================
let ws = null;
let audioContext = null;
let mediaStream = null;
let workletNode = null;
let scriptProcessor = null;
let isRecording = false;
let sessionCount = 0;
let totalWords = 0;
let currentLanguage = '—';
let finalTranscript = '';
let pendingChunks = [];
let chunkTimer = null;

// ============================================================
// DOM references
// ============================================================
const micBtn     = document.getElementById('micBtn');
const startBtn   = document.getElementById('startBtn');
const stopBtn    = document.getElementById('stopBtn');
const clearBtn   = document.getElementById('clearBtn');
const saveBtn    = document.getElementById('saveBtn');
const statusBadge  = document.getElementById('statusBadge');
const statusText   = document.getElementById('statusText');
const interimBox   = document.getElementById('interimBox');
const finalBox     = document.getElementById('finalBox');
const finalPlaceholder = document.getElementById('finalPlaceholder');
const finalTextEl  = document.getElementById('finalText');
const copyBtn      = document.getElementById('copyBtn');
const langDetected = document.getElementById('langDetected');
const langDetectedText = document.getElementById('langDetectedText');
const sessionCountEl = document.getElementById('sessionCount');
const wordCountEl    = document.getElementById('wordCount');
const langCard       = document.getElementById('langCard');
const connCard       = document.getElementById('connCard');
const visualizerEl   = document.getElementById('visualizer');
const menuToggle     = document.getElementById('menuToggle');
const sidebar        = document.getElementById('sidebar');

// ============================================================
// Visualizer setup
// ============================================================
function initVisualizer() {
  visualizerEl.innerHTML = '';
  for (let i = 0; i < VISUALIZER_BARS; i++) {
    const bar = document.createElement('div');
    bar.className = 'visualizer-bar';
    bar.style.height = '4px';
    visualizerEl.appendChild(bar);
  }
}

function animateVisualizer(active, amplitudes) {
  const bars = visualizerEl.querySelectorAll('.visualizer-bar');
  if (!active) {
    visualizerEl.classList.add('idle');
    bars.forEach(b => { b.style.height = '4px'; b.style.background = 'var(--border)'; });
    return;
  }
  visualizerEl.classList.remove('idle');
  bars.forEach((bar, i) => {
    const amp = amplitudes ? amplitudes[i % amplitudes.length] : Math.random();
    const h = Math.max(4, Math.round(amp * 32));
    bar.style.height = `${h}px`;
    bar.style.background = `var(--accent)`;
  });
}

// ============================================================
// Status management
// ============================================================
function setStatus(type, text) {
  statusBadge.className = `status-badge status-${type}`;
  statusText.textContent = text;
  connCard.textContent = text;
}

// ============================================================
// WebSocket management
// ============================================================
function connectWebSocket() {
  return new Promise((resolve, reject) => {
    setStatus('connecting', 'Connecting...');
    ws = new WebSocket(WS_URL);
    ws.binaryType = 'arraybuffer';

    ws.onopen = () => {
      setStatus('connected', 'Connected');
      connCard.textContent = 'Connected';
      resolve();
    };

    ws.onerror = (err) => {
      setStatus('error', 'Connection failed');
      showToast('WebSocket connection failed. Is the server running?', 'error');
      reject(err);
    };

    ws.onclose = () => {
      if (isRecording) {
        setStatus('error', 'Disconnected');
        showToast('WebSocket disconnected unexpectedly.', 'error');
        stopRecording(false);
      } else {
        setStatus('idle', 'Idle');
      }
      ws = null;
    };

    ws.onmessage = handleWsMessage;
  });
}

function sendJson(obj) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(obj));
  }
}

function handleWsMessage(event) {
  let data;
  try {
    data = JSON.parse(event.data);
  } catch {
    return;
  }

  switch (data.type) {
    case 'connected':
      break;

    case 'started':
      setStatus('recording', 'Recording');
      break;

    case 'interim':
      showInterim(data.text);
      break;

    case 'final':
      showFinal(data.text, data.language);
      break;

    case 'stopped':
      handleStopped(data);
      break;

    case 'saved':
      showToast(`Transcription saved (ID: ${data.id})`, 'success');
      break;

    case 'error':
      showToast(`Error: ${data.message}`, 'error');
      if (isRecording) stopRecording(false);
      break;

    case 'pong':
      break;

    default:
      console.warn('Unknown WS message type:', data.type);
  }
}

// ============================================================
// Transcript display
// ============================================================
function showInterim(text) {
  interimBox.innerHTML = '';
  if (text) {
    interimBox.textContent = text;
  } else {
    interimBox.innerHTML = '<span class="placeholder">Interim transcription will appear here while you speak...</span>';
  }
}

function showFinal(text, language) {
  if (!text) return;
  finalTranscript += (finalTranscript ? ' ' : '') + text;
  finalPlaceholder.style.display = 'none';
  finalTextEl.textContent = finalTranscript;
  copyBtn.style.display = 'inline-flex';
  saveBtn.disabled = false;

  // Update language
  if (language) {
    currentLanguage = language;
    langDetected.style.display = 'flex';
    langDetectedText.textContent = language;
    langCard.textContent = language;
  }

  // Update stats
  totalWords = finalTranscript.split(/\s+/).filter(Boolean).length;
  wordCountEl.textContent = totalWords;

  // Clear interim
  interimBox.innerHTML = '<span class="placeholder">Listening for more...</span>';
}

function handleStopped(data) {
  if (data.saved_id) {
    showToast(`Transcription auto-saved (ID: ${data.saved_id})`, 'success');
    sessionCount++;
    sessionCountEl.textContent = sessionCount;
  } else if (data.transcript) {
    showToast('Recording stopped. No transcript was auto-saved (empty).', 'info');
  }
  setStatus('connected', 'Connected');
}

// ============================================================
// Audio capture
// ============================================================
async function startAudio() {
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        sampleRate: SAMPLE_RATE,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      }
    });
  } catch (err) {
    if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
      showToast('Microphone permission denied. Please allow mic access and try again.', 'error');
    } else {
      showToast(`Microphone error: ${err.message}`, 'error');
    }
    throw err;
  }

  audioContext = new AudioContext({ sampleRate: SAMPLE_RATE });
  const source = audioContext.createMediaStreamSource(mediaStream);

  // Try AudioWorklet first (modern browsers), fallback to ScriptProcessor
  try {
    await audioContext.audioWorklet.addModule('/js/pcm-processor.js');
    workletNode = new AudioWorkletNode(audioContext, 'pcm-processor');
    source.connect(workletNode);
    workletNode.connect(audioContext.destination);

    // Buffer chunks and flush periodically
    workletNode.port.onmessage = (e) => {
      if (!isRecording) return;
      const int16 = e.data; // Int16Array
      pendingChunks.push(int16.buffer.slice(0));
    };

    chunkTimer = setInterval(flushChunks, CHUNK_INTERVAL_MS);

  } catch (workletErr) {
    console.warn('AudioWorklet unavailable, using ScriptProcessor fallback:', workletErr);
    // ScriptProcessor fallback (deprecated but widely supported)
    scriptProcessor = audioContext.createScriptProcessor(4096, 1, 1);
    source.connect(scriptProcessor);
    scriptProcessor.connect(audioContext.destination);

    scriptProcessor.onaudioprocess = (e) => {
      if (!isRecording) return;
      const float32 = e.inputBuffer.getChannelData(0);
      const int16 = float32ToInt16(float32);
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(int16.buffer);
      }
      // Animate visualizer
      animateVisualizer(true, Array.from(float32).slice(0, VISUALIZER_BARS).map(v => Math.abs(v)));
    };
  }
}

function flushChunks() {
  if (!pendingChunks.length || !ws || ws.readyState !== WebSocket.OPEN) return;

  // Merge all pending Int16Array chunks into one
  const totalBytes = pendingChunks.reduce((s, b) => s + b.byteLength, 0);
  const merged = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of pendingChunks) {
    merged.set(new Uint8Array(chunk), offset);
    offset += chunk.byteLength;
  }
  pendingChunks = [];
  ws.send(merged.buffer);

  // Visualizer animation
  const fake = Array.from({ length: VISUALIZER_BARS }, () => Math.random() * 0.6 + 0.1);
  animateVisualizer(true, fake);
}

function stopAudio() {
  clearInterval(chunkTimer);
  pendingChunks = [];

  if (workletNode) {
    workletNode.disconnect();
    workletNode = null;
  }
  if (scriptProcessor) {
    scriptProcessor.disconnect();
    scriptProcessor = null;
  }
  if (mediaStream) {
    mediaStream.getTracks().forEach(t => t.stop());
    mediaStream = null;
  }
  if (audioContext) {
    audioContext.close();
    audioContext = null;
  }
  animateVisualizer(false);
}

// ============================================================
// Float32 → Int16 conversion
// ============================================================
function float32ToInt16(float32) {
  const int16 = new Int16Array(float32.length);
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    int16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
  }
  return int16;
}

// ============================================================
// Recording control
// ============================================================
async function startRecording() {
  if (isRecording) return;

  // Connect WS if not already
  if (!ws || ws.readyState !== WebSocket.OPEN) {
    try {
      await connectWebSocket();
    } catch {
      return;
    }
  }

  // Start audio capture
  try {
    await startAudio();
  } catch {
    return;
  }

  // Tell backend to open Gemini session
  sendJson({ type: 'start' });
  isRecording = true;

  // Update UI
  micBtn.classList.add('recording');
  startBtn.disabled = true;
  stopBtn.disabled = false;
  micBtn.title = 'Click to stop recording';
  document.querySelector('.mic-btn i').className = 'bi bi-stop-fill';
  document.querySelector('.mic-btn i').style.fontSize = '36px';
  micLabel.textContent = 'Recording... Click to Stop';
  interimBox.innerHTML = '<span class="placeholder">Listening...</span>';
  setStatus('recording', 'Recording');
  showToast('Recording started. Speak now!', 'info');
}

async function stopRecording(sendStop = true) {
  if (!isRecording && sendStop) return;

  isRecording = false;
  stopAudio();

  if (sendStop && ws && ws.readyState === WebSocket.OPEN) {
    sendJson({ type: 'stop' });
  }

  // Update UI
  micBtn.classList.remove('recording');
  startBtn.disabled = false;
  stopBtn.disabled = true;
  document.querySelector('.mic-btn i').className = 'bi bi-mic-fill';
  micLabel.textContent = 'Click to Start Recording';
  micBtn.title = 'Click to start recording';
  interimBox.innerHTML = '<span class="placeholder">Interim transcription will appear here while you speak...</span>';

  if (finalTranscript) {
    setStatus('connected', 'Connected');
  } else {
    setStatus('idle', 'Idle');
  }
}

// ============================================================
// Save transcription manually
// ============================================================
function saveTranscription() {
  if (!finalTranscript.trim()) {
    showToast('Nothing to save.', 'warning');
    return;
  }
  sendJson({ type: 'save', transcript: finalTranscript, language: currentLanguage });
}

// ============================================================
// Clear
// ============================================================
function clearAll() {
  finalTranscript = '';
  totalWords = 0;
  currentLanguage = '—';
  finalPlaceholder.style.display = '';
  finalTextEl.textContent = '';
  copyBtn.style.display = 'none';
  interimBox.innerHTML = '<span class="placeholder">Interim transcription will appear here while you speak...</span>';
  langDetected.style.display = 'none';
  saveBtn.disabled = true;
  wordCountEl.textContent = '0';
  langCard.textContent = '—';
}

// ============================================================
// Copy to clipboard
// ============================================================
async function copyTranscript() {
  if (!finalTranscript) return;
  try {
    await navigator.clipboard.writeText(finalTranscript);
    showToast('Copied to clipboard!', 'success');
    copyBtn.innerHTML = '<i class="bi bi-check"></i> Copied';
    setTimeout(() => { copyBtn.innerHTML = '<i class="bi bi-clipboard"></i> Copy'; }, 2000);
  } catch {
    showToast('Copy failed. Please select and copy manually.', 'error');
  }
}

// ============================================================
// Toast notifications
// ============================================================
function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const icons = {
    success: '<i class="bi bi-check-circle-fill toast-icon"></i>',
    error:   '<i class="bi bi-x-circle-fill toast-icon"></i>',
    info:    '<i class="bi bi-info-circle-fill toast-icon"></i>',
    warning: '<i class="bi bi-exclamation-triangle-fill toast-icon"></i>',
  };
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `${icons[type] || icons.info}<span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => { toast.style.opacity = '0'; toast.style.transition = 'opacity 0.3s'; setTimeout(() => toast.remove(), 300); }, 4000);
}

// ============================================================
// Modal helpers
// ============================================================
function closeModal(id) {
  document.getElementById(id).classList.remove('open');
}

function showError(msg) {
  document.getElementById('errorModalText').textContent = msg;
  document.getElementById('errorModal').classList.add('open');
}

// ============================================================
// Event listeners
// ============================================================
micBtn.addEventListener('click', () => {
  if (isRecording) stopRecording(true);
  else startRecording();
});

startBtn.addEventListener('click', startRecording);
stopBtn.addEventListener('click', () => stopRecording(true));
clearBtn.addEventListener('click', clearAll);
saveBtn.addEventListener('click', saveTranscription);
copyBtn.addEventListener('click', copyTranscript);

menuToggle.addEventListener('click', () => {
  sidebar.classList.toggle('mobile-open');
});

// Close modals on overlay click
document.querySelectorAll('.modal-overlay').forEach(el => {
  el.addEventListener('click', (e) => {
    if (e.target === el) el.classList.remove('open');
  });
});

// ============================================================
// Init
// ============================================================
initVisualizer();
animateVisualizer(false);

// Pre-connect WebSocket on page load
connectWebSocket().catch(() => {
  // Show non-blocking warning; user can still try starting recording
  showToast('Backend not reachable. Make sure the server is running.', 'warning');
});
