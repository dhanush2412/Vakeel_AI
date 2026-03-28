# RAG Chatbot Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a polished, Google-style enterprise frontend (3 static files) for the existing FastAPI RAG chatbot backend.

**Architecture:** Three static files (`frontend/index.html`, `frontend/style.css`, `frontend/app.js`) served by FastAPI via `StaticFiles`. The frontend calls `/health`, `/query`, and `/upload` on `http://localhost:8000`. CORS middleware is added to the backend so the Vercel-deployed frontend can also reach it.

**Tech Stack:** Vanilla HTML5, CSS3 (custom properties + animations), ES2020 JS (fetch, async/await) — zero dependencies. Google Sans via Google Fonts CDN. FastAPI `StaticFiles` for local serving.

---

## File Map

| File | Action | Purpose |
|---|---|---|
| `frontend/index.html` | Create | Complete page markup, links to CSS/JS |
| `frontend/style.css` | Create | All styles, CSS variables, animations |
| `frontend/app.js` | Create | All interactivity, API calls, state |
| `api/main.py` | Modify | Add CORS middleware + StaticFiles mount |

---

## Task 1: Add CORS + Static Files to FastAPI

**Files:**
- Modify: `api/main.py`

- [ ] **Step 1: Add CORS middleware and StaticFiles import**

  Open `api/main.py`. After the existing imports block (after `from fastapi.responses import JSONResponse`), add:

  ```python
  from fastapi.middleware.cors import CORSMiddleware
  from fastapi.staticfiles import StaticFiles
  ```

- [ ] **Step 2: Register CORS middleware**

  Immediately after `app = FastAPI(...)` (around line 38), add:

  ```python
  app.add_middleware(
      CORSMiddleware,
      allow_origins=["*"],
      allow_methods=["GET", "POST"],
      allow_headers=["*"],
  )
  ```

- [ ] **Step 3: Mount StaticFiles at the end of the file**

  Before the `if __name__ == "__main__":` block (after the `/upload` endpoint), add:

  ```python
  # Serve frontend — must come after all API routes
  import os as _os
  _frontend_dir = _os.path.join(_os.path.dirname(__file__), "..", "frontend")
  if _os.path.isdir(_frontend_dir):
      app.mount("/", StaticFiles(directory=_frontend_dir, html=True), name="frontend")
  ```

- [ ] **Step 4: Verify the server still starts**

  Run from the `rag-chatbot/` directory:
  ```bash
  uvicorn api.main:app --reload --port 8000
  ```
  Expected output contains: `Application startup complete.` — no import errors.

- [ ] **Step 5: Create the frontend directory**

  ```bash
  mkdir -p frontend
  ```

- [ ] **Step 6: Commit**

  ```bash
  git add api/main.py
  git commit -m "feat: add CORS middleware and StaticFiles mount for frontend"
  ```

---

## Task 2: index.html — Complete Markup

**Files:**
- Create: `frontend/index.html`

- [ ] **Step 1: Write index.html**

  Create `frontend/index.html` with this exact content:

  ```html
  <!DOCTYPE html>
  <html lang="en">
  <head>
    <meta charset="UTF-8"/>
    <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
    <title>RAG Assistant — Enterprise Knowledge Base</title>
    <link rel="preconnect" href="https://fonts.googleapis.com"/>
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
    <link href="https://fonts.googleapis.com/css2?family=Google+Sans:wght@400;500;600;700&family=Roboto:wght@300;400;500&display=swap" rel="stylesheet"/>
    <link rel="stylesheet" href="style.css"/>
  </head>
  <body>

    <!-- ── NAVBAR ── -->
    <nav class="navbar">
      <div class="nav-logo">
        <svg viewBox="0 0 24 24"><path d="M9 3L5 6.99h3V14h2V6.99h3L9 3zm7 14.01V10h-2v7.01h-3L15 21l4-3.99h-3z"/></svg>
      </div>
      <span class="nav-title">RAG Assistant</span>
      <span class="nav-subtitle">/ Enterprise Knowledge Base</span>
      <div class="nav-right">
        <div class="health-badge offline" id="health-badge">
          <div class="health-dot" id="health-dot"></div>
          <span id="health-text">Checking…</span>
        </div>
        <button class="btn-new-chat" id="btn-new-chat">
          <svg viewBox="0 0 24 24" fill="currentColor"><path d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/></svg>
          New Chat
        </button>
      </div>
    </nav>

    <!-- ── MAIN ── -->
    <main class="main" id="main">

      <!-- Upload zone -->
      <div class="upload-zone" id="upload-zone">
        <div class="upload-icon">
          <svg viewBox="0 0 24 24"><path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM14 13v4h-4v-4H7l5-5 5 5h-3z"/></svg>
        </div>
        <div class="upload-text">
          <h4>Upload Documents</h4>
          <p>Drag &amp; drop PDF or PPTX · Max 50 MB · Multiple files supported</p>
        </div>
        <button class="btn-browse" id="btn-browse">Browse Files</button>
        <input type="file" id="file-input" accept=".pdf,.pptx" hidden/>
      </div>

      <!-- Upload progress (hidden until upload starts) -->
      <div class="upload-progress" id="upload-progress">
        <div class="upload-progress-label" id="upload-progress-label">Uploading…</div>
        <div class="upload-progress-track">
          <div class="upload-progress-fill"></div>
        </div>
      </div>

      <!-- Upload result chips -->
      <div class="upload-chips" id="upload-chips"></div>

      <!-- Chat messages -->
      <div class="chat-area" id="chat-area">
        <div class="session-label" id="session-label"></div>
      </div>

    </main>

    <!-- ── INPUT BAR (fixed bottom) ── -->
    <div class="input-bar-wrap">
      <div class="input-bar">
        <input
          type="text"
          id="chat-input"
          placeholder="Ask a question about your documents…"
          autocomplete="off"
        />
        <button class="btn-send" id="btn-send" title="Send (Enter)">
          <svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>
        </button>
      </div>
    </div>

    <script src="app.js"></script>
  </body>
  </html>
  ```

- [ ] **Step 2: Verify structure in browser**

  With the FastAPI server running (`uvicorn api.main:app --reload --port 8000`), open `http://localhost:8000` in a browser.

  Expected: a blank dark page loads without JS errors in the console. The `<title>` reads "RAG Assistant — Enterprise Knowledge Base".

- [ ] **Step 3: Commit**

  ```bash
  git add frontend/index.html
  git commit -m "feat: add index.html markup"
  ```

---

## Task 3: style.css — Complete Styles and Animations

**Files:**
- Create: `frontend/style.css`

- [ ] **Step 1: Write style.css**

  Create `frontend/style.css` with this exact content:

  ```css
  /* ── CSS VARIABLES ── */
  :root {
    --bg:             #1b1f2a;
    --surface:        #24283a;
    --surface-hover:  #272c40;
    --primary:        #4285f4;
    --primary-dark:   #1a73e8;
    --success:        #34a853;
    --warning:        #fbbc04;
    --error:          #ea4335;
    --text:           #e8eaed;
    --text-muted:     #9aa0a6;
    --text-dim:       #5f6368;
    --border:         rgba(255,255,255,0.08);
    --border-light:   rgba(255,255,255,0.12);
    --border-subtle:  rgba(255,255,255,0.07);
    --shadow-sm:      0 2px 8px rgba(0,0,0,0.3);
    --shadow-md:      0 4px 24px rgba(0,0,0,0.4);
  }

  /* ── RESET ── */
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  html { height: 100%; }
  body {
    font-family: 'Google Sans', 'Roboto', -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100%;
    display: flex;
    flex-direction: column;
    font-size: 14px;
    line-height: 1.5;
  }

  /* ── NAVBAR ── */
  .navbar {
    height: 64px;
    background: var(--bg);
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    padding: 0 24px;
    gap: 12px;
    position: sticky;
    top: 0;
    z-index: 100;
    backdrop-filter: blur(12px);
    animation: slideDown 0.4s ease-out;
  }
  .nav-logo {
    width: 34px; height: 34px;
    background: linear-gradient(135deg, #4285f4 0%, #1a73e8 100%);
    border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 2px 8px rgba(66,133,244,0.4);
    flex-shrink: 0;
  }
  .nav-logo svg { width: 18px; height: 18px; fill: white; }
  .nav-title { font-size: 16px; font-weight: 600; color: var(--text); letter-spacing: 0.2px; }
  .nav-subtitle { font-size: 12px; color: var(--text-dim); font-weight: 400; }
  .nav-right { margin-left: auto; display: flex; align-items: center; gap: 12px; }

  .health-badge {
    display: flex; align-items: center; gap: 6px;
    border-radius: 20px;
    padding: 5px 12px;
    font-size: 11.5px; font-weight: 500;
    border: 1px solid transparent;
    transition: all 0.3s;
  }
  .health-badge.online  { background: rgba(52,168,83,0.1);  border-color: rgba(52,168,83,0.25);  color: var(--success); }
  .health-badge.offline { background: rgba(234,67,53,0.1);  border-color: rgba(234,67,53,0.25);  color: var(--error);   }
  .health-dot { width: 7px; height: 7px; border-radius: 50%; transition: background 0.3s; }
  .health-badge.online  .health-dot { background: var(--success); animation: pulseGreen 2s ease-in-out infinite; }
  .health-badge.offline .health-dot { background: var(--error); }

  .btn-new-chat {
    display: flex; align-items: center; gap: 6px;
    background: transparent;
    border: 1px solid var(--border-light);
    border-radius: 8px;
    padding: 7px 14px;
    color: var(--text); font-size: 13px; font-weight: 500;
    cursor: pointer;
    transition: background 0.2s, border-color 0.2s;
    font-family: inherit;
  }
  .btn-new-chat:hover { background: rgba(255,255,255,0.06); border-color: rgba(255,255,255,0.25); }
  .btn-new-chat svg { width: 14px; height: 14px; }

  /* ── MAIN ── */
  .main {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 28px 20px 140px;
    overflow-y: auto;
    scroll-behavior: smooth;
  }

  /* ── UPLOAD ZONE ── */
  .upload-zone {
    width: 100%; max-width: 700px;
    background: var(--surface);
    border: 1.5px dashed rgba(66,133,244,0.35);
    border-radius: 14px;
    padding: 16px 20px;
    display: flex; align-items: center; gap: 14px;
    cursor: pointer;
    transition: border-color 0.25s, background 0.25s;
    margin-bottom: 28px;
    animation: fadeInUp 0.5s ease-out 0.1s both;
  }
  .upload-zone:hover,
  .upload-zone.drag-over { border-color: var(--primary); background: var(--surface-hover); }
  .upload-icon {
    width: 42px; height: 42px;
    background: rgba(66,133,244,0.1);
    border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
  }
  .upload-icon svg { width: 20px; height: 20px; fill: var(--primary); }
  .upload-text h4 { font-size: 13.5px; font-weight: 600; color: var(--text); }
  .upload-text p  { font-size: 11.5px; color: var(--text-muted); margin-top: 2px; }
  .btn-browse {
    margin-left: auto;
    background: var(--primary);
    color: white; font-size: 12px; font-weight: 600;
    border: none; border-radius: 8px;
    padding: 8px 16px; cursor: pointer;
    transition: background 0.2s;
    white-space: nowrap;
    font-family: inherit;
  }
  .btn-browse:hover { background: var(--primary-dark); }

  /* Upload progress */
  .upload-progress {
    width: 100%; max-width: 700px;
    background: var(--surface);
    border-radius: 14px;
    padding: 14px 20px;
    margin-bottom: 16px;
    display: none;
  }
  .upload-progress.visible { display: block; animation: fadeInUp 0.3s ease-out; }
  .upload-progress-label { font-size: 12px; color: var(--text-muted); margin-bottom: 8px; }
  .upload-progress-track { height: 4px; background: rgba(255,255,255,0.07); border-radius: 2px; overflow: hidden; }
  .upload-progress-fill {
    height: 100%; border-radius: 2px;
    background: linear-gradient(90deg, var(--primary), #38bdf8);
    animation: shimmer 1.5s ease-in-out infinite;
    width: 100%;
  }

  /* Upload chips */
  .upload-chips {
    width: 100%; max-width: 700px;
    display: flex; flex-wrap: wrap; gap: 8px;
    margin-bottom: 16px;
  }
  .upload-chip {
    display: flex; align-items: center; gap: 6px;
    border-radius: 8px; padding: 6px 12px; font-size: 12px;
    animation: fadeInUp 0.25s ease-out;
  }
  .upload-chip.success { background: rgba(52,168,83,0.1);  border: 1px solid rgba(52,168,83,0.25);  color: var(--success); }
  .upload-chip.error   { background: rgba(234,67,53,0.1);  border: 1px solid rgba(234,67,53,0.25);  color: var(--error);   }
  .upload-chip svg { flex-shrink: 0; }

  /* ── CHAT AREA ── */
  .chat-area {
    width: 100%; max-width: 700px;
    display: flex; flex-direction: column; gap: 20px;
  }
  .session-label {
    font-size: 11px; color: var(--text-dim);
    text-align: center; letter-spacing: 0.5px;
    min-height: 16px;
  }

  /* User bubble */
  .msg-user { display: flex; justify-content: flex-end; animation: fadeInUp 0.3s ease-out; }
  .bubble-user {
    background: var(--primary);
    color: white;
    border-radius: 20px 20px 4px 20px;
    padding: 12px 18px;
    max-width: 72%;
    font-size: 14px; line-height: 1.55;
    box-shadow: 0 2px 12px rgba(66,133,244,0.3);
    word-wrap: break-word;
  }

  /* AI message */
  .msg-ai { display: flex; flex-direction: column; gap: 10px; animation: fadeInUp 0.3s ease-out; }
  .msg-ai-row { display: flex; align-items: flex-start; gap: 12px; }
  .ai-avatar {
    width: 32px; height: 32px;
    background: linear-gradient(135deg, #4285f4, #1a73e8);
    border-radius: 50%; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 2px 8px rgba(66,133,244,0.3);
    margin-top: 2px;
  }
  .ai-avatar svg { width: 16px; height: 16px; fill: white; }

  .bubble-ai {
    background: var(--surface);
    border: 1px solid var(--border-subtle);
    border-radius: 4px 20px 20px 20px;
    padding: 14px 18px;
    max-width: 85%;
    font-size: 14px; line-height: 1.65;
    color: var(--text);
    word-wrap: break-word;
  }

  /* Confidence */
  .confidence-row {
    display: flex; align-items: center; gap: 10px;
    margin-top: 10px; padding-top: 10px;
    border-top: 1px solid var(--border-subtle);
  }
  .conf-label { font-size: 10.5px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.8px; white-space: nowrap; }
  .conf-track { flex: 1; height: 5px; background: rgba(255,255,255,0.07); border-radius: 3px; overflow: hidden; }
  .conf-fill  { height: 100%; border-radius: 3px; width: 0%; transition: width 0.6s ease-out 0.2s; }
  .conf-fill.high   { background: linear-gradient(90deg, #34a853, #4caf50); }
  .conf-fill.medium { background: linear-gradient(90deg, #fbbc04, #f59e0b); }
  .conf-fill.low    { background: linear-gradient(90deg, #ea4335, #f87171); }
  .conf-value        { font-size: 12px; font-weight: 600; white-space: nowrap; }
  .conf-value.high   { color: var(--success); }
  .conf-value.medium { color: var(--warning); }
  .conf-value.low    { color: var(--error);   }

  .low-conf-warning {
    display: flex; align-items: center; gap: 6px;
    margin-top: 8px;
    background: rgba(251,188,4,0.08);
    border: 1px solid rgba(251,188,4,0.2);
    border-radius: 6px; padding: 6px 10px;
    font-size: 11.5px; color: var(--warning);
  }

  /* Source chips */
  .sources-row { display: flex; flex-wrap: wrap; gap: 6px; margin-left: 44px; }
  .source-chip {
    display: flex; align-items: center; gap: 6px;
    background: rgba(66,133,244,0.08);
    border: 1px solid rgba(66,133,244,0.2);
    border-radius: 8px; padding: 5px 11px;
    font-size: 11.5px; color: var(--text-muted);
    cursor: pointer; user-select: none;
    transition: background 0.2s, border-color 0.2s, color 0.2s;
  }
  .source-chip:hover,
  .source-chip.active {
    background: rgba(66,133,244,0.15);
    border-color: rgba(66,133,244,0.4);
    color: var(--text);
  }
  .chip-dot   { width: 5px; height: 5px; background: var(--primary); border-radius: 50%; flex-shrink: 0; }
  .chip-score { color: var(--primary); font-weight: 600; }

  /* Source snippet */
  .source-snippet {
    margin-left: 44px;
    background: rgba(66,133,244,0.05);
    border: 1px solid rgba(66,133,244,0.15);
    border-radius: 8px; padding: 10px 14px;
    font-size: 12px; color: var(--text-muted); line-height: 1.6;
    display: none;
    animation: fadeInUp 0.2s ease-out;
  }
  .source-snippet.visible { display: block; }
  .snippet-header { font-size: 11px; color: var(--primary); font-weight: 600; margin-bottom: 6px; }

  /* Typing indicator */
  .typing-bubble {
    background: var(--surface);
    border: 1px solid var(--border-subtle);
    border-radius: 4px 20px 20px 20px;
    padding: 14px 18px;
    display: flex; gap: 5px; align-items: center;
  }
  .typing-dot {
    width: 7px; height: 7px;
    background: var(--primary); border-radius: 50%;
    animation: bounce 1.3s ease-in-out infinite;
  }
  .typing-dot:nth-child(2) { animation-delay: 0.15s; }
  .typing-dot:nth-child(3) { animation-delay: 0.30s; }

  /* Error */
  .error-msg {
    display: flex; align-items: center; gap: 8px;
    background: rgba(234,67,53,0.08);
    border: 1px solid rgba(234,67,53,0.2);
    border-radius: 8px; padding: 8px 12px;
    font-size: 12px; color: var(--error);
    margin-left: 44px;
  }
  .btn-retry {
    margin-left: auto;
    background: transparent;
    border: 1px solid rgba(234,67,53,0.4);
    border-radius: 5px; padding: 3px 10px;
    color: var(--error); font-size: 11px;
    cursor: pointer; font-family: inherit;
    transition: background 0.2s;
  }
  .btn-retry:hover { background: rgba(234,67,53,0.1); }

  /* ── INPUT BAR ── */
  .input-bar-wrap {
    position: fixed; bottom: 0; left: 0; right: 0;
    background: linear-gradient(to top, var(--bg) 75%, transparent);
    padding: 16px 20px 24px;
    display: flex; justify-content: center;
  }
  .input-bar {
    width: 100%; max-width: 700px;
    background: var(--surface);
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 16px;
    padding: 12px 14px 12px 18px;
    display: flex; align-items: center; gap: 10px;
    box-shadow: var(--shadow-md), 0 0 0 1px rgba(66,133,244,0.08);
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  .input-bar:focus-within {
    border-color: rgba(66,133,244,0.4);
    box-shadow: var(--shadow-md), 0 0 0 3px rgba(66,133,244,0.1);
  }
  .input-bar input {
    flex: 1; background: transparent; border: none; outline: none;
    color: var(--text); font-size: 14px; font-family: inherit;
  }
  .input-bar input::placeholder { color: var(--text-dim); }
  .input-bar input:disabled      { opacity: 0.6; cursor: not-allowed; }

  .btn-send {
    width: 36px; height: 36px;
    background: var(--primary);
    border: none; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    cursor: pointer; flex-shrink: 0;
    transition: background 0.2s, transform 0.1s, opacity 0.2s;
  }
  .btn-send:hover:not(:disabled) { background: var(--primary-dark); transform: scale(1.05); }
  .btn-send:active:not(:disabled){ transform: scale(0.95); }
  .btn-send:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
  .btn-send svg { width: 16px; height: 16px; fill: white; }

  /* ── ANIMATIONS ── */
  @keyframes slideDown {
    from { transform: translateY(-64px); opacity: 0; }
    to   { transform: translateY(0);     opacity: 1; }
  }
  @keyframes fadeInUp {
    from { opacity: 0; transform: translateY(12px); }
    to   { opacity: 1; transform: translateY(0);    }
  }
  @keyframes bounce {
    0%,60%,100% { transform: translateY(0);    opacity: 0.5; }
    30%          { transform: translateY(-6px); opacity: 1;   }
  }
  @keyframes pulseGreen {
    0%,100% { box-shadow: 0 0 0 0   rgba(52,168,83,0.4); }
    50%     { box-shadow: 0 0 0 4px rgba(52,168,83,0);   }
  }
  @keyframes shimmer {
    0%,100% { opacity: 0.6; }
    50%     { opacity: 1;   }
  }

  /* ── RESPONSIVE ── */
  @media (max-width: 600px) {
    .navbar { padding: 0 16px; }
    .nav-subtitle { display: none; }
    .main { padding: 16px 12px 130px; }
    .upload-zone { flex-wrap: wrap; }
    .btn-browse { margin-left: 0; }
  }
  ```

- [ ] **Step 2: Verify styles in browser**

  Reload `http://localhost:8000`. Expected:
  - Dark navy background `#1b1f2a`
  - Navbar slides down with Google Sans font
  - Upload zone visible with dashed blue border
  - No layout overflow or horizontal scroll

- [ ] **Step 3: Commit**

  ```bash
  git add frontend/style.css
  git commit -m "feat: add complete CSS styles and animations"
  ```

---

## Task 4: app.js — Complete Frontend Logic

**Files:**
- Create: `frontend/app.js`

- [ ] **Step 1: Write app.js**

  Create `frontend/app.js` with this exact content:

  ```js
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
    lastQuery:      '',     // for retry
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
        <span>${escapeHtml(src.file)} · p.${src.page}</span>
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
              ${escapeHtml(src.file)} &mdash; Page ${src.page} &mdash; Score ${Number(src.score).toFixed(3)}
            </div>
            ${escapeHtml(src.text_snippet)}`;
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
    document.getElementById(retryId)?.addEventListener('click', onRetry);
    scrollToBottom();
  }

  // ── SUBMIT / QUERY ────────────────────────────────────────
  async function handleSubmit() {
    const text = dom.chatInput.value.trim();
    if (!text || state.isLoading) return;

    state.lastQuery = text;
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
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!['.pdf', '.pptx'].includes(ext)) {
      addUploadChip(`${file.name} — unsupported format (PDF or PPTX only)`, 'error');
      return;
    }

    showUploadProgress(file.name);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch(`${BACKEND_URL}/upload`, { method: 'POST', body: formData });
      hideUploadProgress();
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
        throw new Error(err.detail ?? `HTTP ${res.status}`);
      }
      const data = await res.json();
      state.uploadedDocs.push({ name: file.name, chunks: data.chunks_created, docId: data.doc_id });
      addUploadChip(`${file.name} · ${data.chunks_created} chunks indexed`, 'success');
    } catch (err) {
      hideUploadProgress();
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
  ```

- [ ] **Step 2: Verify in browser — health check**

  Reload `http://localhost:8000`. Expected within 2 seconds:
  - Health badge turns green with pulsing dot and text "API Online"
  - No console errors

  If badge stays red/Offline: check FastAPI is running on port 8000 and `/health` returns 200.

- [ ] **Step 3: Verify — send a message**

  Type `What is supervised learning?` in the input and press Enter. Expected:
  - User bubble appears (blue, right-aligned)
  - Typing indicator appears (3 bouncing blue dots)
  - After response: AI bubble appears with answer text, animated confidence bar, and source chips

- [ ] **Step 4: Verify — source chip expand**

  Click a source chip below an AI answer. Expected:
  - Chip highlights (active state)
  - Snippet card appears below chips with file name, page, score, and excerpt text
  - Clicking same chip again collapses the snippet

- [ ] **Step 5: Verify — upload**

  Drag a PDF onto the upload zone or click "Browse Files" and select a PDF. Expected:
  - Upload zone highlights on drag-over
  - Progress bar appears with shimmer animation
  - On success: green chip appears showing `filename.pdf · N chunks indexed`

- [ ] **Step 6: Verify — New Chat**

  Click "New Chat". Expected:
  - All messages clear
  - Session label clears
  - Input receives focus

- [ ] **Step 7: Verify — low confidence**

  Query something unrelated to indexed documents (e.g. `What is the GDP of France?`). Expected:
  - Confidence bar fills red/low (< 35%)
  - Amber warning chip appears: "Low confidence — verify answer with source documents"

- [ ] **Step 8: Commit**

  ```bash
  git add frontend/app.js
  git commit -m "feat: complete frontend JS — query, upload, health, new chat"
  ```

---

## Task 5: End-to-End Verification

- [ ] **Step 1: Full flow test**

  With the server running:

  1. Open `http://localhost:8000` — page loads, health turns green
  2. Upload `data/ML_Fundamentals.txt` (rename to `.pdf` if needed, or use `data/Labour Act.pdf`)
  3. Type `What is supervised learning?` → send → verify answer + confidence + sources
  4. Click a source chip → verify snippet expands
  5. Click same chip again → snippet collapses
  6. Type `Explain unsupervised learning` → send → verify second conversation turn
  7. Click "New Chat" → verify chat clears
  8. Disconnect the FastAPI server → reload page → verify health badge goes red (Offline)

- [ ] **Step 2: Responsive check**

  Resize browser to 375px width. Expected:
  - Navbar subtitle hidden (`.nav-subtitle` display: none)
  - Upload zone wraps cleanly
  - Chat bubbles don't overflow

- [ ] **Step 3: Final commit**

  ```bash
  git add .
  git commit -m "feat: polished enterprise RAG chatbot frontend — complete"
  ```

---

## Vercel Deployment Note

To deploy the frontend to Vercel:

1. Change `BACKEND_URL` in `frontend/app.js` from `http://localhost:8000` to your deployed FastAPI URL (e.g., `https://your-api.railway.app`)
2. Create a `vercel.json` in `frontend/`:
   ```json
   { "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }] }
   ```
3. Deploy the `frontend/` folder to Vercel via `vercel --cwd frontend`
