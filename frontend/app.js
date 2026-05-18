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
  mode:           'lawyer',  // 'lawyer' (multi-agent) | 'quick' (single-turn /query)
  chatSessionId:  null,   // multi-agent server-side session id
};

// Agent display metadata
const AGENT_META = {
  intake:        { label: 'Intake',         icon: '🤝', color: '#4285f4' },
  interrogator:  { label: 'Paralegal',      icon: '❓', color: '#fbbc04' },
  researcher:    { label: 'Researcher',     icon: '🔍', color: '#9aa0a6' },
  advocate:      { label: 'Advocate',       icon: '⚖️', color: '#34a853' },
  reviewer:      { label: 'Reviewer',       icon: '✅', color: '#a142f4' },
};

// ── DOM CACHE ────────────────────────────────────────────
let dom = {};

function cacheDom() {
  dom = {
    healthBadge:          document.getElementById('health-badge'),
    healthText:           document.getElementById('health-text'),
    btnNewChat:           document.getElementById('btn-new-chat'),
    btnDraft:             document.getElementById('btn-draft'),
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
    btnMic:               document.getElementById('btn-mic'),
    main:                 document.getElementById('main'),
    draftModal:           document.getElementById('draft-modal'),
    draftClose:           document.getElementById('draft-close'),
    draftFields:          document.getElementById('draft-fields'),
    draftOutput:          document.getElementById('draft-output'),
    btnDraftGenerate:     document.getElementById('btn-draft-generate'),
    modeLawyer:           document.getElementById('mode-lawyer'),
    modeQuick:            document.getElementById('mode-quick'),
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

  const reasoning   = data.reasoning_steps   ?? [];
  const hallu       = data.hallucination_check ?? [];
  const unsupported = hallu.filter(h => !h.supported).length;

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

        <div class="action-row">
          <button class="btn-speak" id="speak-${msgId}" title="Read answer aloud">
            <svg viewBox="0 0 24 24" fill="currentColor"><path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z"/></svg>
            Speak
          </button>
          ${reasoning.length ? `
            <button class="reasoning-toggle" data-target="reasoning-${msgId}">
              <svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>
              Show Reasoning (${reasoning.length} steps)
            </button>` : ''}
          ${hallu.length ? `
            <button class="hallucination-toggle ${unsupported > 0 ? 'has-warning' : ''}" data-target="hallu-${msgId}">
              <svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4zm-2 16l-4-4 1.41-1.41L10 14.17l6.59-6.59L18 9l-8 8z"/></svg>
              Grounding Check${unsupported > 0 ? ` (${unsupported} flagged)` : ' ✓'}
            </button>` : ''}
        </div>

        ${reasoning.length ? `
          <div class="reasoning-panel" id="reasoning-${msgId}">
            <div class="reasoning-panel-title">Chain-of-Thought Reasoning</div>
            <ol>${reasoning.map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ol>
          </div>` : ''}

        ${hallu.length ? `
          <div class="hallucination-panel" id="hallu-${msgId}">
            <div class="hallucination-title">Source Grounding (Hallucination Check)</div>
            ${hallu.map(h => `
              <div class="hallucination-item ${h.supported ? 'supported' : 'unsupported'}">
                <span class="hallucination-score">${h.supported ? '✓' : '!'} ${(h.max_similarity * 100).toFixed(0)}%</span>
                ${escapeHtml(h.sentence)}
              </div>`).join('')}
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

  // Wire up TTS speak button
  const speakBtn = document.getElementById(`speak-${msgId}`);
  if (speakBtn) speakBtn.addEventListener('click', () => speakText(data.answer));

  // Wire up toggleable panels (CoT + hallucination)
  div.querySelectorAll('[data-target]').forEach(btn => {
    btn.addEventListener('click', () => {
      const panel = document.getElementById(btn.dataset.target);
      if (panel) panel.classList.toggle('visible');
    });
  });

  renderSourceChips(msgId, data.sources ?? []);
  scrollToBottom();
}

// ── VOICE: Text-to-Speech ────────────────────────────────
function speakText(text) {
  if (!('speechSynthesis' in window)) {
    alert('Your browser does not support speech synthesis.');
    return;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = 'en-US';
  utterance.rate = 1.0;
  utterance.pitch = 1.0;
  window.speechSynthesis.speak(utterance);
}

// ── VOICE: Speech-to-Text ────────────────────────────────
let recognition = null;
let isRecognizing = false;

function initVoiceInput() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    dom.btnMic.title = 'Voice input not supported in this browser';
    dom.btnMic.disabled = true;
    dom.btnMic.style.opacity = '0.4';
    return;
  }

  recognition = new SR();
  recognition.lang = 'en-US';
  recognition.interimResults = false;
  recognition.continuous = false;

  recognition.onstart = () => {
    isRecognizing = true;
    dom.btnMic.classList.add('recording');
    dom.btnMic.title = 'Listening… click to stop';
  };
  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    dom.chatInput.value = transcript;
    dom.chatInput.focus();
  };
  recognition.onerror = (event) => {
    console.warn('Speech recognition error:', event.error);
  };
  recognition.onend = () => {
    isRecognizing = false;
    dom.btnMic.classList.remove('recording');
    dom.btnMic.title = 'Speak (voice input)';
  };

  dom.btnMic.addEventListener('click', () => {
    if (isRecognizing) {
      recognition.stop();
    } else {
      try { recognition.start(); }
      catch (e) { console.warn('Could not start recognition:', e); }
    }
  });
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
async function handleQuickQuery(text) {
  const sessionSnapshot = state.sessionId;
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

// ── DRAFT DOCUMENT ───────────────────────────────────────
const DRAFT_FIELD_DEFS = {
  fir: [
    { key: 'police_station',       label: 'Police Station',         type: 'text' },
    { key: 'district',             label: 'District',               type: 'text' },
    { key: 'state',                label: 'State',                  type: 'text' },
    { key: 'fir_no',               label: 'FIR No.',                type: 'text' },
    { key: 'complainant_name',     label: 'Complainant Name',       type: 'text' },
    { key: 'complainant_guardian', label: "Father's / Husband's Name", type: 'text' },
    { key: 'complainant_age',      label: 'Age',                    type: 'text' },
    { key: 'complainant_phone',    label: 'Contact Number',         type: 'text' },
    { key: 'complainant_occupation', label: 'Occupation',           type: 'text' },
    { key: 'complainant_address',  label: 'Address',                type: 'textarea', full: true },
    { key: 'offence_date',         label: 'Date of Offence',        type: 'text' },
    { key: 'offence_time',         label: 'Time of Offence',        type: 'text' },
    { key: 'offence_place',        label: 'Place of Offence',       type: 'text', full: true },
    { key: 'ipc_sections',         label: 'IPC Sections',           type: 'text', full: true },
    { key: 'facts',                label: 'Brief Facts',            type: 'textarea', full: true },
    { key: 'accused_name',         label: 'Accused Name',           type: 'text' },
    { key: 'accused_description',  label: 'Accused Description',    type: 'text' },
    { key: 'accused_address',      label: 'Accused Address',        type: 'textarea', full: true },
    { key: 'property_details',     label: 'Property Involved',      type: 'textarea', full: true },
  ],
  petition: [
    { key: 'court_name',           label: 'Court Name',             type: 'text' },
    { key: 'court_location',       label: 'Court Location',         type: 'text' },
    { key: 'case_no',              label: 'Case No.',               type: 'text' },
    { key: 'year',                 label: 'Year',                   type: 'text' },
    { key: 'petitioner_name',      label: 'Petitioner Name',        type: 'text' },
    { key: 'petitioner_guardian',  label: "Father's / Husband's Name", type: 'text' },
    { key: 'petitioner_age',       label: 'Petitioner Age',         type: 'text' },
    { key: 'petitioner_occupation', label: 'Petitioner Occupation', type: 'text' },
    { key: 'petitioner_address',   label: 'Petitioner Address',     type: 'textarea', full: true },
    { key: 'respondent_name',      label: 'Respondent Name',        type: 'text' },
    { key: 'respondent_description', label: 'Respondent Description', type: 'text' },
    { key: 'respondent_address',   label: 'Respondent Address',     type: 'textarea', full: true },
    { key: 'legal_provision',      label: 'Legal Provision',        type: 'text', full: true },
    { key: 'facts',                label: 'Facts of the Case',      type: 'textarea', full: true },
    { key: 'grounds',              label: 'Grounds for Petition',   type: 'textarea', full: true },
    { key: 'prayer',               label: 'Prayer',                 type: 'textarea', full: true },
    { key: 'advocate_name',        label: 'Advocate Name',          type: 'text', full: true },
  ],
  notice: [
    { key: 'sender_name',          label: 'Sender Name',            type: 'text' },
    { key: 'sender_description',   label: 'Sender Description',     type: 'text' },
    { key: 'sender_address',       label: 'Sender Address',         type: 'textarea', full: true },
    { key: 'recipient_name',       label: 'Recipient Name',         type: 'text' },
    { key: 'recipient_address',    label: 'Recipient Address',      type: 'textarea', full: true },
    { key: 'advocate_name',        label: 'Advocate Name',          type: 'text' },
    { key: 'advocate_phone',       label: 'Advocate Phone',         type: 'text' },
    { key: 'advocate_address',     label: 'Advocate Address',       type: 'textarea', full: true },
    { key: 'notice_no',            label: 'Notice No.',             type: 'text' },
    { key: 'subject',              label: 'Subject',                type: 'text', full: true },
    { key: 'facts',                label: 'Facts',                  type: 'textarea', full: true },
    { key: 'legal_violation',      label: 'Legal Violation',        type: 'text', full: true },
    { key: 'demand',               label: 'Demand from Recipient',  type: 'textarea', full: true },
    { key: 'response_days',        label: 'Response Period (days)', type: 'text' },
  ],
};

let currentDraftType = 'fir';

function renderDraftFields(type) {
  currentDraftType = type;
  const fields = DRAFT_FIELD_DEFS[type];
  dom.draftFields.innerHTML = fields.map(f => {
    const cls = f.full ? 'draft-field full' : 'draft-field';
    const input = f.type === 'textarea'
      ? `<textarea data-key="${f.key}" placeholder="${f.label}…"></textarea>`
      : `<input type="text" data-key="${f.key}" placeholder="${f.label}…"/>`;
    return `<div class="${cls}"><label>${f.label}</label>${input}</div>`;
  }).join('');
  dom.draftOutput.classList.remove('visible');
  dom.draftOutput.textContent = '';
}

async function generateDraft() {
  const fields = {};
  dom.draftFields.querySelectorAll('[data-key]').forEach(el => {
    if (el.value.trim()) fields[el.dataset.key] = el.value.trim();
  });

  dom.btnDraftGenerate.disabled = true;
  dom.btnDraftGenerate.textContent = 'Generating…';

  try {
    const res = await fetch(`${BACKEND_URL}/draft`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_type: currentDraftType, fields }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      throw new Error(err.detail ?? `HTTP ${res.status}`);
    }
    const data = await res.json();
    showDraftOutput(data.rendered_text);
  } catch (err) {
    alert('Draft failed: ' + err.message);
  } finally {
    dom.btnDraftGenerate.disabled = false;
    dom.btnDraftGenerate.textContent = 'Generate Document';
  }
}

function showDraftOutput(text) {
  dom.draftOutput.innerHTML = '';
  const pre = document.createElement('div');
  pre.textContent = text;
  dom.draftOutput.appendChild(pre);

  const actions = document.createElement('div');
  actions.className = 'draft-output-actions';
  actions.innerHTML = `
    <button class="btn-copy-draft" id="btn-copy-draft">Copy to Clipboard</button>
    <button class="btn-download-draft" id="btn-download-draft">Download .txt</button>`;
  dom.draftOutput.appendChild(actions);
  dom.draftOutput.classList.add('visible');

  document.getElementById('btn-copy-draft').addEventListener('click', () => {
    navigator.clipboard.writeText(text).then(() => {
      const btn = document.getElementById('btn-copy-draft');
      const orig = btn.textContent;
      btn.textContent = 'Copied!';
      setTimeout(() => { btn.textContent = orig; }, 1500);
    });
  });
  document.getElementById('btn-download-draft').addEventListener('click', () => {
    const blob = new Blob([text], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${currentDraftType}_${Date.now()}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  });
}

function openDraftModal() {
  renderDraftFields('fir');
  document.querySelectorAll('.draft-tab').forEach(t => {
    t.classList.toggle('active', t.dataset.type === 'fir');
  });
  dom.draftModal.classList.add('visible');
}

function initDraft() {
  dom.btnDraft.addEventListener('click', openDraftModal);
  dom.draftClose.addEventListener('click', () => dom.draftModal.classList.remove('visible'));
  dom.draftModal.addEventListener('click', (e) => {
    if (e.target === dom.draftModal) dom.draftModal.classList.remove('visible');
  });
  document.querySelectorAll('.draft-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.draft-tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      renderDraftFields(tab.dataset.type);
    });
  });
  dom.btnDraftGenerate.addEventListener('click', generateDraft);
}

// ── MULTI-AGENT CHAT (Lawyer Mode) ───────────────────────
async function startLawyerSession() {
  try {
    const res = await fetch(`${BACKEND_URL}/chat/start`, { method: 'POST' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.chatSessionId = data.session_id;
    appendAgentMessage(data.greeting);
  } catch (err) {
    appendErrorMessage('Could not start a lawyer session: ' + err.message, startLawyerSession);
  }
}

async function handleLawyerSubmit(text) {
  const sessionSnapshot = state.sessionId;
  appendUserMessage(text);
  showTypingIndicator();

  try {
    const res = await fetch(`${BACKEND_URL}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: state.chatSessionId, message: text }),
    });
    removeTypingIndicator();
    if (state.sessionId !== sessionSnapshot) return;

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      throw new Error(err.detail ?? `HTTP ${res.status}`);
    }
    const data = await res.json();
    state.chatSessionId = data.session_id;
    data.messages.forEach(msg => appendAgentMessage(msg));
  } catch (err) {
    removeTypingIndicator();
    if (state.sessionId !== sessionSnapshot) return;
    const query = state.lastQuery;
    appendErrorMessage(err.message, () => {
      dom.chatInput.value = query;
      handleSubmit();
    });
  }
}

function appendAgentMessage(msg) {
  const meta    = AGENT_META[msg.agent] || { label: msg.agent, icon: '🤖', color: '#9aa0a6' };
  const msgId   = `agent-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
  const sources = msg.sources ?? [];

  const div = document.createElement('div');
  div.className = `msg-ai msg-agent-${msg.agent}`;
  div.innerHTML = `
    <div class="msg-ai-row">
      <div class="ai-avatar agent-avatar" style="background: ${meta.color}20; color: ${meta.color}; border: 1px solid ${meta.color}55;">
        <span style="font-size: 14px;">${meta.icon}</span>
      </div>
      <div class="bubble-ai">
        <div class="agent-label" style="color: ${meta.color};">${meta.label} Agent</div>
        <div class="answer-text">${escapeHtml(msg.content)}</div>
        ${sources.length ? `
          <button class="btn-speak" id="speak-${msgId}" title="Read aloud">
            <svg viewBox="0 0 24 24" fill="currentColor"><path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"/></svg>
            Speak
          </button>` : ''}
      </div>
    </div>
    ${sources.length ? `<div class="sources-row" id="sources-${msgId}"></div>
                        <div class="source-snippet" id="snippet-${msgId}"></div>` : ''}`;

  dom.chatArea.appendChild(div);

  if (sources.length) {
    const speakBtn = document.getElementById(`speak-${msgId}`);
    if (speakBtn) speakBtn.addEventListener('click', () => speakText(msg.content));
    renderSourceChips(msgId, sources);
  }
  scrollToBottom();
}

// ── MODE SWITCH ──────────────────────────────────────────
function setMode(mode) {
  state.mode = mode;
  dom.modeLawyer.classList.toggle('active', mode === 'lawyer');
  dom.modeQuick.classList.toggle('active', mode === 'quick');
  dom.chatInput.placeholder = mode === 'lawyer'
    ? 'Tell the lawyer what happened…'
    : 'Ask a question about your documents…';
  clearChat();
  if (mode === 'lawyer') {
    if (!dom.sessionLabel.textContent) {
      dom.sessionLabel.textContent = `Today · ${formatTime()}`;
    }
    startLawyerSession();
  }
}

// Dispatcher: routes input to either lawyer (multi-agent) or quick (single-turn) flow
async function handleSubmit() {
  const text = dom.chatInput.value.trim();
  if (!text || state.isLoading) return;
  state.lastQuery = text;
  dom.chatInput.value = '';
  setLoading(true);
  if (!dom.sessionLabel.textContent) {
    dom.sessionLabel.textContent = `Today · ${formatTime()}`;
  }
  try {
    if (state.mode === 'lawyer') {
      await handleLawyerSubmit(text);
    } else {
      await handleQuickQuery(text);
    }
  } finally {
    setLoading(false);
  }
}

// ── INIT ─────────────────────────────────────────────────
function init() {
  cacheDom();
  checkHealth();
  setInterval(checkHealth, 30000);
  initUpload();
  initVoiceInput();
  initDraft();

  dom.btnNewChat.addEventListener('click', () => {
    clearChat();
    state.chatSessionId = null;
    if (state.mode === 'lawyer') startLawyerSession();
  });
  dom.btnSend.addEventListener('click', handleSubmit);
  dom.chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  });
  dom.modeLawyer.addEventListener('click', () => setMode('lawyer'));
  dom.modeQuick.addEventListener('click', () => setMode('quick'));

  // Auto-start lawyer session on page load
  setTimeout(() => {
    if (state.mode === 'lawyer') startLawyerSession();
  }, 300);
}

document.addEventListener('DOMContentLoaded', init);
