# Video Lens frontend

A React + JavaScript interface for the Video Lens FastAPI backend, built with Vite.
It keeps the original design, Motion animations, local fonts, and walkthrough.

## Run

From this directory:

```powershell
npm ci
npm run dev
```

Open http://127.0.0.1:3000. The landing page links to `/workspace/`; **Try the walkthrough** works without the Python server or model credentials.

The /youtube/ page includes a local Docker setup guide, GitHub source and ZIP links,
copyable Windows/macOS/Linux commands, and a YouTube link handoff to the local
workspace. See the root README.md for the complete local workflow.

For real video analysis, open a second terminal in the project root:

```powershell
.\.venv\Scripts\python.exe -m backend.main
```

The FastAPI backend uses FFmpeg, Whisper, and configured provider credentials. Install `requirements-web.txt` from the project root first (see the root README). Model calls happen only when you analyze a recording or ask about a real analyzed video. The server listens on 127.0.0.1:8001. For a different server address, copy `.env.example` to `.env.local`, change `VITE_ASSISTANT_API_URL`, and restart Vite. Production defaults to the same-origin `/api`; provider keys belong only in the root backend `.env`.

## Included interactions

- File picker and drag-and-drop, supported-format and 150 MB validation.
- YouTube link validation; English and Hinglish selection.
- Actual job stages, cancellation, and errors that preserve the input.
- Summary, searchable transcript, action items, decisions, and open questions.
- Keyboard-accessible notes tabs and mobile view selection.
- Transcript-based chat; prepared local answers in the walkthrough.
- PDF downloads and transcript copy. Notes stay in the current page only; download the PDF before leaving.
- Video playback, scrubbing, audio control, and fullscreen.
- Responsive workspace with a mobile notes/chat switch.
- Reduced-motion support throughout.

## Build and verify

```powershell
npm run build
npm run check:interactions
```

To also check browser requests and CORS against a running FastAPI backend:

```powershell
$env:CHECK_API_URL = "http://127.0.0.1:8001"
npm run check:interactions
```

Vite builds the frontend to `dist/`; `npm run preview` serves it on port 3000.
Docker serves `dist/` through Nginx and proxies `/api/` to FastAPI.
The interaction check launches headless Chrome, serves the build locally, and tests
the actual controls. Install `requirements-dev.txt` and run `python -m pytest tests -q`
from the project root to test the backend without provider calls. The frontend is
plain JavaScript, so there is no TypeScript type-check command.

`src/services/api.js` owns API requests and polling. `src/hooks/useAnalysis.js` manages
submission, progress, errors, cancellation, and aborts on unmount, leaving the
workspace component focused on the interface. The Python API routes are in
`backend/routes.py`; recording processing lives in `backend/processing/`.

## Folder map

```text
src/
  main.jsx        Starts React and loads CSS
  App.jsx         Maps URLs to pages
  pages/          Home, Workspace, Youtube, Privacy, NotFound, route metadata
  components/     Reusable UI: VideoPlayer, NotesPanel, AssistantChat, SessionView
  hooks/          Analysis lifecycle
  services/       FastAPI requests
  utils/          PDF export and text formatting
  data/           Walkthrough notes
  config/         Site name
  styles/         CSS
public/           Images, fonts, demo video, design assets
index.html        Shared HTML and metadata
vite.config.js    Build configuration and static page output
```

Normal HTML links preserve direct page loads, anchors, query strings, back/forward,
and refresh behavior. The build writes HTML for `/`, `/workspace/`, `/youtube/`,
`/privacy/`, and `404.html`, including page titles and descriptions.

## Design tools and assets

`motion` is used for tabs, view changes, and chat messages. The design-kit assets
in `public/assets/` contain only the styles, shared loaders, fluted-glass effect,
and letter animation used by the current app. Unused galleries, sample photos,
icons, fragments, and design-kit test pages have been removed. Motion+ is not required.

The CC0 flower footage comes from MDN Web Docs. The poster was extracted from that footage. The walkthrough’s lesson, transcript, notes, and answers are authored fixtures for trying the interface; they are not a claimed live transcription of the flower clip. Onest and JetBrains Mono are locally hosted Google Fonts. No customer names, prices, testimonials, or usage figures were invented.

The Render Docker service runs the static frontend and Python API together. GROQ_API_KEY and your model provider's LLM_API_KEY are server-side secrets. Set LLM_MODEL and LLM_BASE_URL to select an OpenAI-compatible model API for notes and chat. Visitors do not need a GPU. Uploads are temporary, and notes are held only for the current page; download a PDF before leaving. Render's free service sleeps while idle, so the first request may be delayed.
