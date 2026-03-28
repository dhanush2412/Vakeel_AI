# RAG Chatbot Frontend — Design Spec
**Date:** 2026-03-28
**Status:** Approved

---

## Overview

A polished, professional enterprise-grade frontend for the existing RAG chatbot FastAPI backend. Built as three static files (index.html, style.css, app.js) — no build step, deployable to Vercel as a static site.

---

## Design Language

**Inspiration:** Google Material Design 3 / Gemini interface
**Typography:** Google Sans (primary), Roboto (fallback) — loaded via Google Fonts CDN
**Color palette:**
- Background: `#1b1f2a` (dark navy)
- Surface: `#24283a` (card/bubble background)
- Primary accent: `#4285f4` (Google blue)
- Success/online: `#34a853` (Google green)
- Text primary: `#e8eaed`
- Text muted: `#9aa0a6`
- Border subtle: `rgba(255,255,255,0.07–0.10)`

---

## File Structure

```
rag-chatbot/
├── frontend/
│   ├── index.html     # Markup and structure
│   ├── style.css      # All styles and animations
│   └── app.js         # All interactivity and API calls
```

FastAPI serves the `frontend/` directory as static files at `/`. The existing `/query`, `/upload`, `/health` endpoints are called from `app.js`.

---

## Components

### 1. Navbar (sticky, top)
- App logo (rounded square, blue gradient) + "RAG Assistant" title + "/ Enterprise Knowledge Base" subtitle
- Right side: animated pulsing green health badge (calls `GET /health` on load and every 30s), "New Chat" button
- Background: `#1b1f2a` with bottom border + `backdrop-filter: blur(12px)`
- Animated gradient shimmer on load

### 2. Upload Zone (below navbar, above chat)
- Full-width card (max 700px centered), dashed blue border
- Upload icon + title "Upload Documents" + subtitle with accepted formats
- "Browse Files" button (blue) — triggers hidden `<input type="file">`
- Accepts `.pdf` and `.pptx` via `POST /upload` (multipart)
- On upload: replaces zone with a progress bar animation, then shows a success chip ("filename.pdf · 23 chunks indexed")
- Drag-and-drop support (dragover/drop events)

### 3. Chat Area (scrollable, centered column, max-width 700px)
- Session timestamp label at top ("Today · HH:MM AM")
- **User messages:** right-aligned, blue bubble (`#4285f4`), rounded `20px 20px 4px 20px`
- **AI messages:** left-aligned, dark surface bubble (`#24283a`), rounded `4px 20px 20px 20px`, with AI avatar (blue circle)
- Messages animate in with CSS: `opacity 0→1` + `translateY(12px→0)` over 300ms
- Auto-scrolls to latest message

### 4. Confidence Bar (inside each AI bubble)
- Thin separator line, then: "CONFIDENCE" label + animated fill bar + percentage
- Fill color: green (`#34a853`) for ≥60%, yellow (`#fbbc04`) for 35–59%, red (`#ea4335`) for <35%
- Bar width animates from 0% to actual value on message appear
- If `low_confidence: true`, shows a subtle amber warning chip below the bar

### 5. Source Chips (below each AI bubble)
- Pill-style chips: blue dot + filename + page + similarity score
- Hover: brightens border and text
- Click: expands an inline card showing the full `text_snippet` from that source
- Max 5 chips per message (matching API top_k)

### 6. Typing Indicator
- Shown while awaiting API response
- AI avatar + bubble with 3 bouncing blue dots (staggered CSS animation, 1.3s loop)
- Replaced by actual answer on response

### 7. Input Bar (fixed, bottom)
- Fixed to viewport bottom with frosted gradient fade
- Rounded input field (max 700px) + send button (blue, 36×36px rounded square)
- `Enter` key submits, `Shift+Enter` adds newline
- Send button rotates slightly and fades on submit (CSS transition)
- Disabled + grayed out while response is in flight

### 8. New Chat
- Clears `chatHistory` array in `app.js`, removes all message DOM nodes, resets session timestamp

---

## Animations

| Element | Animation |
|---|---|
| Page load | Navbar slides down from top (translateY -64px → 0, 400ms ease-out) |
| Each new message | Fade in + slide up (opacity 0→1, translateY 12→0, 300ms) |
| Typing dots | Bounce loop (translateY, staggered, 1.3s infinite) |
| Confidence bar fill | Width 0% → actual%, 600ms ease-out, delayed 200ms after message appears |
| Health dot | Pulsing glow ring (box-shadow scale, 2s infinite) |
| Send button | Scale 1→0.95 on click, returns 0.15s |
| Upload hover | Border-color + background transition (250ms) |
| Source chip hover | Border + text color transition (200ms) |
| Upload progress | Indeterminate shimmer bar while uploading |

---

## API Integration (app.js)

```
GET  /health        → poll every 30s, update health badge
POST /query         → body: {query, top_k:5}, on user submit
POST /upload        → multipart form, on file select/drop
```

**Query flow:**
1. Append user message to DOM
2. Show typing indicator
3. `POST /query` with `{query: inputValue, top_k: 5}`
4. On response: remove typing indicator, append AI message with confidence bar + source chips
5. On error (network / 5xx): show inline error chip in red with retry button

**Health flow:**
- On load: call `/health`, set badge to green "API Online" or red "API Offline"
- Poll every 30 seconds, update badge state

**Upload flow:**
1. Show indeterminate progress bar in upload zone
2. `POST /upload` with FormData
3. On success: show green success chip "filename · N chunks indexed"
4. On error: show red error message, allow retry

---

## State Management (app.js, no framework)

```js
const state = {
  chatHistory: [],        // [{role, content, sources, confidence}]
  isLoading: false,       // blocks input while waiting
  uploadedDocs: [],       // [{name, chunks, docId}]
  backendOnline: false,   // drives health badge
}
```

All DOM manipulation is vanilla JS. No React, no Vue, no libraries.

---

## Deployment

**Local (dev):**
`api/main.py` is updated to mount `frontend/` as `StaticFiles` at `/` using `app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")`. Run `uvicorn api.main:app`.

**Vercel (prod):**
The `frontend/` directory is deployed as a Vercel static site. The API backend is deployed separately (Railway / Render / Vercel serverless). A `BACKEND_URL` constant at the top of `app.js` switches between local (`http://localhost:8000`) and the deployed API base URL. For Vercel, set `BACKEND_URL` to the Railway/Render API URL.

---

## Out of Scope
- Authentication / login
- Multi-user sessions
- Persistent chat history (server-side)
- Mobile-native layout (responsive is fine, native app is not)
