# Video Lens

Video Lens is a full-stack generative AI assistant that turns meetings, lectures,
interviews, and other recordings into useful notes. Upload a video or audio file,
or try a public YouTube link, to get a transcript, summary, action items, key
decisions, and open questions. Ask follow-up questions using transcript-based
retrieval, then download everything as a PDF.

The app opens without sign-in and keeps no browser video library. Notes live in
the current tab; save your PDF before leaving. Temporary source uploads are
removed after processing, and server-side sessions expire.

**[Live app](https://video-lens.onrender.com)** ·
**[Local YouTube setup guide](https://video-lens.onrender.com/youtube/)** ·
**[Source code](https://github.com/Vishesh162/VIDEO-LENS)**

## Features

- Stream video/audio uploads up to 150 MB to disk without loading the whole file into RAM.
- English transcription with Groq Whisper; optional Sarvam processing for Hinglish.
- Configurable model provider for summaries, action items, decisions, questions, and chat.
- Searchable transcript and answers grounded in retrieved transcript passages.
- PDF export, video playback, analysis progress, and cancellation.
- Responsive React interface with a local setup guide and copyable Docker commands.
- A prepared walkthrough that works without provider keys.

## How it works

    Recording -> FFmpeg audio chunks -> Whisper/Sarvam transcript
        -> Your configured language model -> Notes + transcript-grounded chat -> PDF

The frontend uses React, JavaScript, Vite, and Motion. A Python FastAPI backend
handles uploads and background jobs. FFmpeg prepares audio, Groq hosts Whisper,
and an OpenAI-compatible chat API provides notes and answers. The default hosted
configuration uses lightweight in-memory transcript search; optional vector search
is available with the full local dependencies. Docker serves the frontend and API
together through Nginx.

## Run the full interface locally

Install Docker Desktop and Git, then open a terminal:

    git clone https://github.com/Vishesh162/VIDEO-LENS.git
    cd VIDEO-LENS

Copy the environment template in Windows PowerShell:

    Copy-Item .env.example .env

Or in a macOS / Linux shell:

    cp .env.example .env

Open .env in your editor and fill in:

- GROQ_API_KEY: hosted Whisper for English transcription.
- LLM_API_KEY: your chosen model provider's API key.
- LLM_MODEL: the exact model ID offered by that provider.
- LLM_BASE_URL: that provider's OpenAI-compatible API base URL.
- SARVAM_API_KEY: optional, needed for Hinglish recordings.

Keep your keys private. They belong in .env, not the frontend or GitHub.
The Groq configuration does not require a local GPU. Provider quotas still apply.

### Choose your language model

Use any open model offered through a provider's **OpenAI-compatible chat
completions API**. All three LLM settings must come from the same provider:

    LLM_API_KEY=your-provider-api-key
    LLM_MODEL=your-provider-model-id
    LLM_BASE_URL=https://your-provider.example/v1

The URL above is a placeholder: replace it with your provider's documented base
URL and use its exact model ID. An API key by itself does not select the model.
The same configuration is used for every note section and chat. Providers with
only a different, native API format need a separate adapter.

Existing deployments retain their previous DeepSeek configuration when these
three generic settings are left unset. Transcription credentials are separate
from your notes/chat model credentials.

With Docker Desktop running, build and launch:

    docker build -t video-lens .
    docker run --rm --env-file .env -p 127.0.0.1:8080:8080 video-lens

Open http://127.0.0.1:8080/workspace/. Upload a recording up to 150 MB,
or choose YouTube link, paste a public video URL, and click Analyze video.
Keep the terminal open; press Ctrl+C to stop. Relaunch with the same Docker run
command. Rebuild after pulling code updates.

The interactive setup guide is at /youtube/. It includes a source ZIP link
for users who prefer downloading the repository instead of cloning it.
After extracting the ZIP, open a terminal in VIDEO-LENS-main and start with
copying .env.example.

YouTube requests originate from your machine when running locally. This can help
when a shared cloud server is blocked, but local access is not guaranteed:
private, restricted, or blocked videos may still fail. Upload the recording
instead when needed.

## Development without Docker

Install Python 3.11+ (3.11 or 3.12 for optional local models), Node.js 24, and
FFmpeg. Make sure `ffmpeg -version` works in your terminal. From the project
root, run these Windows PowerShell commands:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Fill in provider settings in .env, then start the API:
.\.venv\Scripts\python.exe -m backend.main
```

Keep an existing `.env` if you already configured your keys. In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:3000/workspace/. The API is at
http://127.0.0.1:8001; interactive API documentation is at `/docs`.
The equivalent ASGI command is
`python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001`.
Use **one worker**: jobs and sessions live in process memory. `HOST` and `PORT`
configure `python -m backend.main`; the Docker launcher sets the private API
port to 8001 and uses `PORT` for Nginx.

On macOS/Linux, use `python3 -m venv .venv`, `.venv/bin/python`, and `cp`
instead of the Windows equivalents above.

### Project layout

```text
backend/
  main.py          FastAPI entry point and startup/shutdown
  routes.py        Health, analysis, status, cancellation, chat
  http.py          Shared origin policy and JSON errors
  settings.py      Project path and .env loading
  jobs.py          In-memory jobs, cancellation, expiration, cleanup
  uploads.py       Bounded uploads, JSON input, YouTube validation
  processing/
    pipeline.py    Recording -> transcript -> notes -> chat
    audio.py       FFmpeg conversion, chunks, YouTube downloads
    transcriber.py Groq/local Whisper and Sarvam
    llm.py         Model-provider configuration and text chains
    notes.py       Titles, summaries, actions, decisions, questions
    rag_engine.py  Transcript-based chat
    transcript_search.py, vector_stores.py
deploy/            Nginx and Docker process launcher
tests/             API and AI/audio regression tests
frontend/
  index.html       Shared HTML, fonts, and metadata
  vite.config.js   React build and static page output
  src/
    main.jsx       React entry point and styles
    App.jsx        All page routes in one place
    pages/         Home, Workspace, Youtube, Privacy, NotFound
    components/    Workspace, SessionView, VideoPlayer, NotesPanel, AssistantChat
    hooks/useAnalysis.js  Submission, progress, errors, cancellation
    services/api.js       FastAPI requests and polling
    utils/notes.js        PDF export and transcript formatting
    data/          Prepared walkthrough
    config/        Shared site name
    styles/        CSS
  public/          Fonts, walkthrough media, runtime design assets
  scripts/         Browser interaction checks
```

There is no login or application database. Temporary sessions expire after
`SESSION_TTL_SECONDS` (default 3600); at most 32 finished jobs are retained.
Uploads are limited to 150 MB and removed after processing or rejected requests.
The existing `/api/health`, `/api/analyze`, `/api/jobs/{id}` (GET/DELETE), and
`/api/sessions/{id}/chat` routes keep their JSON formats and status codes.
Requests from the same host, localhost, and `ALLOWED_ORIGINS` are accepted.

The lightweight installation uses hosted transcription and in-memory search.
For optional local Whisper or Chroma/Hugging Face search, install
`requirements.txt` instead and set `WHISPER_PROVIDER=local` or `RAG_BACKEND=vector`.
The vector backend continues to use `vector_db/`; migration does not delete it.

### Cleanup notes

All Python processing code now lives in `backend/processing/`; the old `core/`
and `utils/` folders and root command-line `main.py` are retired. The startup
command stays `python -m backend.main`. Docker copies only `backend/`.
`extractor.py` and `summarizer.py` are combined in `notes.py`, where one shared
loop generates the three structured note sections with the original prompts.
Chat calls its chain directly; temporary sessions no longer duplicate note records.
The workspace delegates job lifecycle to `hooks/useAnalysis.js` and the completed
recording display to `components/SessionView.jsx`, while keeping file/URL inputs in place
across cancelled or failed requests.

The frontend design kit was reduced from 1,256 files to 16 runtime files.
Removed assets include unused icon/diagram libraries, demo pages, test labs,
sample photos, UI fragments, unused effects, and unused moments. The active
fluted-glass effect, letter animation, shared loaders, and styles remain.
The unused `public/media/font-download.css` reference sheet was also removed;
the app and PDF export continue to use their local font files directly.

| Removed from `frontend/public/assets/` | Files | Reason |
| --- | ---: | --- |
| `icons/` | 932 | App uses Lucide React icons |
| `diagrams/` | 6 | No diagram runtime in the app |
| `backgrounds/` extras | 6 | Galleries, metadata, and design checks |
| `effects/` extras | 54 | Unused effects and their demo tools |
| `layout/` extras | 39 | Sample hero pages and photos |
| `moments/` extras | 86 | Unused animations and demos |
| `motion/` extras | 3 | Demo pages and metadata |
| `ui/` extras | 114 | Unused fragments, icons, demos, and labs |

No runtime packages were removed: all declared dependencies are used by the
app, deployment, or supported local-model/vector-search options.

Prompt tests now use real composition with a fake model instead of constructing
temporary modules and mocks for unused providers. The walkthrough and upload
fixtures remain because the UI and bounded-memory tests use them.

## Deploy

The root Dockerfile builds the static frontend and serves it alongside the Python
API through Nginx. The Render blueprint is in render.yaml; add provider keys
in Render's environment settings. The hosted app never needs visitors' GPUs.
For a new deployment, configure GROQ_API_KEY plus LLM_API_KEY, LLM_MODEL, and
LLM_BASE_URL. SARVAM_API_KEY is required only for Hinglish. Rebuild your Docker
image after source updates; provider settings are read from the server environment.

## Verify

    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe -m pytest tests -q
    cd frontend
    npm run build
    $env:CHECK_API_URL = "http://127.0.0.1:8001"
    npm run check:interactions

Browser checks use Google Chrome; set CHROME_PATH if it is installed elsewhere.
Start the API first when using `CHECK_API_URL`. That check only sends health and
invalid-input requests; backend tests mock all AI providers, so verification does
not transcribe recordings or spend provider credits.

The frontend is plain JavaScript: Next.js, TypeScript, their configuration,
type definitions, and type-check command have been removed. `npm run build`
checks that JavaScript/JSX and imports compile; browser tests check behavior.
`App.jsx` maps URLs to pages. Normal links and generated HTML entry files preserve
direct loading, reloads, query strings, and anchors at the existing URLs.
Vite writes `frontend/dist/`, which Nginx serves in Docker. `npm run preview`
serves that production build locally. Development stays on port 3000.
For a separate API host, copy `frontend/.env.example` to `frontend/.env.local`
and set `VITE_ASSISTANT_API_URL`. Production defaults to the same-origin `/api`.
Only public settings belong in `VITE_` variables; provider secrets stay in the
root `.env` used by FastAPI.
