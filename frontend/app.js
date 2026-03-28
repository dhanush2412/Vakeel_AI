'use strict';

// ── CONSTANTS ────────────────────────────────────────────
// Change BACKEND_URL to your deployed API URL for Vercel production
const BACKEND_URL = 'http://localhost:8000';

// ── STATE ────────────────────────────────────────────────
const state = {
  chatHistory:    [],     // [{role, content, sources, confidence}]
  isLoading:      false,
  uploadedDocs:   [],     // [{name, chunks, docId}]
  backendOnline:  false,
  isUploading:    false,  // prevents concurrent upload glitches
  lastQuery:      '',     // for retry
  sessionId:      0,      // increments on clearChat to discard stale responses
};

// ── DOM CACHE ────────────────────────────────────────────
let dom = {};

function cacheDom() {
  dom = {
    healthBadge:          document.getElementById('health-badge'),
    healthText:           document.getElementById('health-text'),
    btnNewChat:           document.getElementById('btn-new-chat'),
    uploadZone:           document.getElementById('upload-zone'),
    fileInput:            document.getElementById('file-input'),
    btnBrowse:            document.getElementById('btn-browse'),
    uploadProgress:       document.getElementById('upload-progress'),
    uploadProgressLabel:  document.getElementById('upload-progress-label'),
    uploadChips:          document.getElementById('upload-chips'),
    chatArea:             document.getElementById('chat-area'),
    sessionLabel:         document.getElementById('session-label'),
    chatInput:            document.getElementById('chat-input'),
    btnSend:              document.getElementById('btn-send'),
    main:                 document.getElementById('main'),
  };
}

// ── UTILITIES ────────────────────────────────────────────
function escapeHtml(str) {
  const d = document.createElement('div');
  d.textContent = String(str ?? '');
  return d.innerHTML;
}

function formatTime() {
  return new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}

function scrollToBottom() {
  dom.main.scrollTo({ top: dom.main.scrollHeight, behavior: 'smooth' });
}

function avatarSvg() {
  return `<div class="ai-avatar">
    <svg viewBox="0 0 24 24"><path d="M9 3L5 6.99h3V14h2V6.99h3L9 3zm7 14.01V10h-2v7.01h-3L15 21l4-3.99h-3z"/></svg>
  </div>`;
}

// ── HEALTH CHECK ─────────────────────────────────────────
async function checkHealth() {
  try {
    const res = await fetch(`${BACKEND_URL}/health`);
    if (!res.ok) throw new Error('not ok');
    const data = await res.json();
    setHealthState(data.status === 'healthy');
  } catch {
    setHealthState(false);
  }
}

function setHealthState(online) {
  state.backendOnline = online;
  dom.healthBadge.className = `health-badge ${online ? 'online' : 'offline'}`;
  dom.healthText.textContent  = online ? 'API Online' : 'API Offline';
}

// ── MESSAGE RENDERING ────────────────────────────────────
function appendUserMessage(text) {
  const div = document.createElement('div');
  div.className = 'msg-user';
  div.innerHTML = `<div class="bubble-user">${escapeHtml(text)}</div>`;
  dom.chatArea.appendChild(div);
  scrollToBottom();
}

function showTypingIndicator() {
  const div = document.createElement('div');
  div.className = 'msg-ai';
  div.id = 'typing-indicator';
  div.innerHTML = `
    <div class="msg-ai-row">
      ${avatarSvg()}
      <div class="typing-bubble">
        <div class="typing-dot"></div>
        <div class="typing-dot"></div>
        <div class="typing-dot"></div>
      </div>
    </div>`;
  dom.chatArea.appendChild(div);
  scrollToBottom();
}

function removeTypingIndicator() {
  document.getElementById('typing-indicator')?.remove();
}

function appendAIMessage(data) {
  const pct       = Math.round((data.confidence ?? 0) * 100);
  const confClass = pct >= 60 ? 'high' : pct >= 35 ? 'medium' : 'low';
  const msgId     = `msg-${Date.now()}`;

  const div = document.createElement('div');
  div.className = 'msg-ai';
  div.innerHTML = `
    <div class="msg-ai-row">
      ${avatarSvg()}
      <div class="bubble-ai">
        <div class="answer-text">${escapeHtml(data.answer)}</div>
        <div class="confidence-row">
          <span class="conf-label">Confidence</span>
          <div class="conf-track">
            <div class="conf-fill ${confClass}" id="conf-fill-${msgId}"></div>
          </div>
          <span class="conf-value ${confClass}">${pct}%</span>
        </div>
        ${data.low_confidence ? `
          <div class="low-conf-warning">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">
              <path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/>
            </svg>
            Low confidence — verify answer with source documents
          </div>` : ''}
      </div>
    </div>
    <div class="sources-row"  id="sources-${msgId}"></div>
    <div class="source-snippet" id="snippet-${msgId}"></div>`;

  dom.chatArea.appendChild(div);

  // Trigger confidence bar animation (needs two frames for CSS transition to fire)
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      const fill = document.getElementById(`conf-fill-${msgId}`);
      if (fill) fill.style.width = `${pct}%`;
    });
  });

  renderSourceChips(msgId, data.sources ?? []);
  scrollToBottom();
}

function renderSourceChips(msgId, sources) {
  const row     = document.getElementById(`sources-${msgId}`);
  const snippet = document.getElementById(`snippet-${msgId}`);
  if (!row || !sources.length) return;

  sources.forEach((src) => {
    const chip = document.createElement('div');
    chip.className = 'source-chip';
    chip.innerHTML = `
      <div class="chip-dot"></div>
      <span>${escapeHtml(src.file)} · p.${Number(src.page)}</span>
      <span class="chip-score">${Number(src.score).toFixed(2)}</span>`;

    chip.addEventListener('click', () => {
      const isActive = chip.classList.contains('active');
      // Deactivate all chips in this message first
      row.querySelectorAll('.source-chip').forEach(c => c.classList.remove('active'));
      if (isActive) {
        snippet.classList.remove('visible');
      } else {
        chip.classList.add('active');
        snippet.innerHTML = `
          <div class="snippet-header">
            ${escapeHtml(src.file)} &mdash; Page ${Number(src.page)} &mdash; Score ${Number(src.score).toFixed(3)}
          </div>
          ${escapeHtml(src.text_snippet || 'No preview available.')}`;
        snippet.classList.add('visible');
      }
    });

    row.appendChild(chip);
  });
}

function appendErrorMessage(text, onRetry) {
  const retryId = `retry-${Date.now()}`;
  const div = document.createElement('div');
  div.className = 'msg-ai';
  div.innerHTML = `
    <div class="msg-ai-row">
      ${avatarSvg()}
      <div class="bubble-ai" style="border-color:rgba(234,67,53,0.25);">
        <span style="color:var(--error);">Could not process your request.</span>
      </div>
    </div>
    <div class="error-msg">
      ${escapeHtml(text)}
      <button class="btn-retry" id="${retryId}">Retry</button>
    </div>`;
  dom.chatArea.appendChild(div);
  const retryBtn = document.getElementById(retryId);
  if (retryBtn) {
    retryBtn.addEventListener('click', () => {
      retryBtn.disabled = true;
      retryBtn.textContent = 'Retrying…';
      onRetry();
    });
  }
  scrollToBottom();
}

// ── SUBMIT / QUERY ────────────────────────────────────────
async function handleSubmit() {
  const text = dom.chatInput.value.trim();
  if (!text || state.isLoading) return;

  state.lastQuery = text;
  const sessionSnapshot = state.sessionId;
  dom.chatInput.value = '';
  setLoading(true);

  if (!dom.sessionLabel.textContent) {
    dom.sessionLabel.textContent = `Today · ${formatTime()}`;
  }

  appendUserMessage(text);
  showTypingIndicator();

  try {
    const res = await fetch(`${BACKEND_URL}/query`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ query: text, top_k: 5 }),
    });

    removeTypingIndicator();

    if (state.sessionId !== sessionSnapshot) return; // chat was cleared

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      throw new Error(err.detail ?? `HTTP ${res.status}`);
    }

    const data = await res.json();
    state.chatHistory.push({ role: 'user',      content: text });
    state.chatHistory.push({ role: 'assistant', content: data.answer, sources: data.sources, confidence: data.confidence });
    appendAIMessage(data);

  } catch (err) {
    removeTypingIndicator();
    if (state.sessionId !== sessionSnapshot) return; // chat was cleared
    const query = state.lastQuery;
    appendErrorMessage(err.message, () => {
      dom.chatInput.value = query;
      handleSubmit();
    });
  } finally {
    setLoading(false);
  }
}

function setLoading(loading) {
  state.isLoading       = loading;
  dom.chatInput.disabled = loading;
  dom.btnSend.disabled   = loading;
}

// ── UPLOAD ───────────────────────────────────────────────
function initUpload() {
  // Click to browse
  dom.btnBrowse.addEventListener('click', (e) => {
    e.stopPropagation();
    dom.fileInput.click();
  });
  dom.uploadZone.addEventListener('click', () => dom.fileInput.click());
  dom.fileInput.addEventListener('change', () => {
    const file = dom.fileInput.files[0];
    if (file) handleFileUpload(file);
    dom.fileInput.value = '';
  });

  // Drag and drop
  dom.uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dom.uploadZone.classList.add('drag-over');
  });
  dom.uploadZone.addEventListener('dragleave', (e) => {
    if (!dom.uploadZone.contains(e.relatedTarget)) {
      dom.uploadZone.classList.remove('drag-over');
    }
  });
  dom.uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dom.uploadZone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file) handleFileUpload(file);
  });
}

async function handleFileUpload(file) {
  if (state.isUploading) return;
  const ext = '.' + file.name.split('.').pop().toLowerCase();
  if (!['.pdf', '.pptx'].includes(ext)) {
    addUploadChip(`${file.name} — unsupported format (PDF or PPTX only)`, 'error');
    return;
  }

  showUploadProgress(file.name);
  state.isUploading = true;
  const formData = new FormData();
  formData.append('file', file);

  try {
    const res = await fetch(`${BACKEND_URL}/upload`, { method: 'POST', body: formData });
    hideUploadProgress();
    state.isUploading = false;
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail ?? `HTTP ${res.status}`);
    }
    const data = await res.json();
    state.uploadedDocs.push({ name: file.name, chunks: data.chunks_created, docId: data.doc_id });
    addUploadChip(`${file.name} · ${data.chunks_created} chunks indexed`, 'success');
  } catch (err) {
    hideUploadProgress();
    state.isUploading = false;
    addUploadChip(`${file.name} — ${err.message}`, 'error');
  }
}

function showUploadProgress(filename) {
  dom.uploadProgressLabel.textContent = `Uploading ${filename}…`;
  dom.uploadProgress.classList.add('visible');
}

function hideUploadProgress() {
  dom.uploadProgress.classList.remove('visible');
}

function addUploadChip(text, type) {
  const iconPath = type === 'success'
    ? '<path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z"/>'
    : '<path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/>';
  const chip = document.createElement('div');
  chip.className = `upload-chip ${type}`;
  chip.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">${iconPath}</svg>${escapeHtml(text)}`;
  dom.uploadChips.appendChild(chip);
}

// ── NEW CHAT ─────────────────────────────────────────────
function clearChat() {
  state.chatHistory = [];
  state.lastQuery   = '';
  state.sessionId  += 1;   // discard any in-flight response
  // Remove all children of chatArea except the session label
  Array.from(dom.chatArea.children).forEach(child => {
    if (child.id !== 'session-label') child.remove();
  });
  dom.sessionLabel.textContent = '';
  dom.chatInput.focus();
}

// ── INIT ─────────────────────────────────────────────────
function init() {
  cacheDom();
  checkHealth();
  setInterval(checkHealth, 30000);
  initUpload();

  dom.btnNewChat.addEventListener('click', clearChat);
  dom.btnSend.addEventListener('click', handleSubmit);
  dom.chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  });
}

document.addEventListener('DOMContentLoaded', init);
