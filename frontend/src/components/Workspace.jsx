import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import {
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  Check,
  FileVideo,
  Headphones,
  Link2,
  Plus,
  Sparkles,
  Upload,
  X,
  Youtube,
} from "lucide-react";
import clsx from "clsx";
import {
  ACCEPTED_EXTENSIONS,
  MAX_UPLOAD_BYTES,
  validateYoutube,
} from "../services/api.js";
import {
  downloadSessionPdf,
  downloadText,
  safeFilename,
} from "../utils/notes.js";
import { useAnalysis } from "../hooks/useAnalysis.js";
import { walkthrough } from "../data/walkthrough.js";
import { SessionView } from "./SessionView.jsx";
import { Brand } from "./Brand.jsx";
export function Workspace() {
  const [session, setSession] = useState(null);
  const [source, setSource] = useState("file");
  const [file, setFile] = useState(null);
  const [youtube, setYoutube] = useState("");
  const [language, setLanguage] = useState("english");
  const [dragging, setDragging] = useState(false);
  const {
    busy,
    stage,
    error,
    setError,
    analyze: runAnalysis,
    cancel: cancelAnalysis,
  } = useAnalysis();
  const [chatActive, setChatActive] = useState(false);
  const [media, setMedia] = useState("");
  const [toast, setToast] = useState("");
  const fileInput = useRef(null);
  const urlInput = useRef(null);
  const objectUrl = useRef("");
  const toastTimer = useRef(null);
  useEffect(() => {
    // Remove storage left by the retired browser library. Notes now stay in this tab only.
    try {
      localStorage.removeItem("ai-video-assistant:library:v1");
    } catch {
      /* Storage may be disabled. */
    }
    const params = new URLSearchParams(window.location.search);
    if (params.get("source") === "youtube") {
      setSource("youtube");
      const link = validateYoutube(params.get("url") || "");
      if (link) setYoutube(link);
    }
    if (params.has("walkthrough")) {
      setSession(walkthrough);
      setMedia("/media/field-notes.mp4");
    }
    return () => {
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      if (toastTimer.current) clearTimeout(toastTimer.current);
    };
  }, []);
  function notify(message) {
    setToast(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(""), 3000);
  }
  function newVideo() {
    if (busy) return;
    setSession(null);
    setChatActive(false);
    setError("");
    setMedia("");
  }
  function openWalkthrough() {
    if (busy) return;
    setSession(walkthrough);
    setMedia("/media/field-notes.mp4");
    setChatActive(false);
    setError("");
  }
  function selectFile(candidate) {
    if (!candidate) return;
    const extension = candidate.name.split(".").pop()?.toLowerCase() || "";
    if (!ACCEPTED_EXTENSIONS.includes(extension)) {
      setError(
        "Choose an MP4, MOV, WebM, MKV, MP3, WAV, M4A, or OGG recording.",
      );
      return;
    }
    if (!candidate.size) {
      setError("This file is empty. Choose a recording with audio or video.");
      return;
    }
    if (candidate.size > MAX_UPLOAD_BYTES) {
      setError("Choose a recording smaller than 150 MB.");
      return;
    }
    setFile(candidate);
    setError("");
  }
  async function analyze() {
    if (busy) return;
    const url = source === "youtube" ? validateYoutube(youtube) : null;
    if (source === "file" && !file) {
      setError("Choose a recording before starting the analysis.");
      fileInput.current?.focus();
      return;
    }
    if (source === "youtube" && !url) {
      setError(
        "Paste a valid HTTPS YouTube video link, such as https://www.youtube.com/watch?v=VIDEO_ID.",
      );
      urlInput.current?.focus();
      return;
    }
    const result = await runAnalysis({
      file: source === "file" ? file || undefined : undefined,
      youtube: url || undefined,
      language,
    });
    if (!result) return;
    if (objectUrl.current) {
      URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = "";
    }
    if (source === "file" && file) {
      objectUrl.current = URL.createObjectURL(file);
      setMedia(objectUrl.current);
    } else {
      setMedia("");
    }
    setSession(result);
    setChatActive(false);
  }
  function cancel() {
    cancelAnalysis();
    notify("Analysis cancelled.");
  }
  async function copyTranscript() {
    if (!session) return;
    try {
      await navigator.clipboard.writeText(session.transcript);
      notify("Transcript copied.");
    } catch {
      downloadText(
        session.transcript,
        `${safeFilename(session.title)}-transcript.txt`,
        "text/plain;charset=utf-8",
      );
      notify("Transcript downloaded.");
    }
  }
  function downloadNotes() {
    if (!session) return;
    void downloadSessionPdf(session, `${safeFilename(session.title)}.pdf`)
      .then(() => notify("PDF downloaded."))
      .catch(() => notify("Couldn’t create the PDF. Please try again."));
  }
  return (
    <div className="workspace-shell">
      <header className="studio-nav">
        <a className="skip-link" href="#workspace-main">
          Skip to workspace
        </a>
        <Brand />
        <span className="studio-breadcrumb">Workspace</span>
        <div className="studio-nav-actions">
          <a
            className="studio-text-button studio-youtube-guide"
            href="/youtube/"
          >
            <Youtube size={15} />
            <span>YouTube · Local setup</span>
          </a>
          <button
            type="button"
            className="studio-text-button"
            onClick={openWalkthrough}
            disabled={busy}
          >
            <Sparkles size={14} />
            Try the walkthrough
          </button>
          {session && (
            <button
              type="button"
              className="studio-text-button"
              onClick={newVideo}
              disabled={busy}
              aria-label="Add a new video"
            >
              <Plus size={15} />
              <span>Add a video</span>
            </button>
          )}
        </div>
      </header>
      <div className="studio-layout">
        <main id="workspace-main" className="studio-main">
          <AnimatePresence initial={false} mode="wait">
            {busy ? (
              <motion.div
                className="processing-view"
                key="processing"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.15 }}
              >
                <div className="processing-orbit">
                  <Headphones size={36} strokeWidth={1.2} />
                </div>
                <h1>
                  A little listening.
                  <br />
                  Something worth keeping.
                </h1>
                <p>
                  Your assistant is working through the recording. Longer videos
                  take more time; your notes appear here when they’re ready.
                </p>
                <div className="processing-stage" role="status">
                  <span className="loading-ring" />
                  {stage}
                </div>
                <button
                  type="button"
                  className="studio-text-button"
                  onClick={cancel}
                >
                  <X size={14} />
                  Cancel analysis
                </button>
              </motion.div>
            ) : session ? (
              <SessionView
                key={session.id}
                session={session}
                media={media}
                chatActive={chatActive}
                onChatChange={setChatActive}
                onCopyTranscript={copyTranscript}
                onDownloadNotes={downloadNotes}
              />
            ) : (
              <motion.div
                className="upload-workspace"
                key="upload"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.15 }}
              >
                <p className="workspace-kicker">
                  <Sparkles size={15} />A place for your next thought
                </p>
                <h1>
                  Start with a video.
                  <br />
                  Keep the good parts.
                </h1>
                <p className="workspace-intro">
                  Drop in a recording or a YouTube link. Get the transcript, the
                  key points, and answers. Download a PDF to keep them.
                </p>
                <form
                  className="upload-box"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void analyze();
                  }}
                  noValidate
                >
                  <div className="source-tabs" aria-label="Recording source">
                    {[
                      { id: "file", label: "Upload a file", icon: Upload },
                      { id: "youtube", label: "YouTube link", icon: Link2 },
                    ].map(({ id, label, icon: Icon }) => (
                      <button
                        key={id}
                        type="button"
                        className={source === id ? "is-active" : ""}
                        aria-pressed={source === id}
                        onClick={() => {
                          setSource(id);
                          setError("");
                        }}
                      >
                        {source === id && (
                          <motion.span
                            className="source-tab-ground"
                            layoutId="source-tab-ground"
                          />
                        )}
                        <Icon size={15} />
                        <span>{label}</span>
                      </button>
                    ))}
                  </div>
                  {source === "file" ? (
                    <div
                      className={clsx("drop-area", dragging && "is-dragging")}
                      onDragOver={(event) => {
                        event.preventDefault();
                        setDragging(true);
                      }}
                      onDragLeave={() => setDragging(false)}
                      onDrop={(event) => {
                        event.preventDefault();
                        setDragging(false);
                        selectFile(event.dataTransfer.files[0]);
                      }}
                    >
                      <input
                        id="video-file"
                        ref={fileInput}
                        type="file"
                        className="sr-only"
                        accept={ACCEPTED_EXTENSIONS.map(
                          (extension) => `.${extension}`,
                        ).join(",")}
                        onChange={(event) => {
                          selectFile(event.target.files?.[0]);
                          event.target.value = "";
                        }}
                        aria-describedby={
                          error ? "upload-error" : "file-formats"
                        }
                      />
                      <label className="sr-only" htmlFor="video-file">
                        Choose a video or audio recording
                      </label>
                      {file ? (
                        <div className="file-selected">
                          <FileVideo size={38} strokeWidth={1.3} />
                          <div className="selected-file-meta">
                            <p>{file.name}</p>
                            <span>
                              {(file.size / 1024 / 1024).toFixed(1)} MB · Ready
                              to analyze
                            </span>
                          </div>
                          <button
                            type="button"
                            className="icon-button"
                            aria-label="Remove selected file"
                            onClick={() => setFile(null)}
                          >
                            <X size={16} />
                          </button>
                        </div>
                      ) : (
                        <>
                          <span className="drop-icon">
                            <Upload size={24} strokeWidth={1.3} />
                          </span>
                          <p>
                            Drop your recording here, or{" "}
                            <button
                              type="button"
                              className="choose-file"
                              onClick={() => fileInput.current?.click()}
                            >
                              choose a file
                            </button>
                          </p>
                          <span id="file-formats">
                            MP4, MOV, WebM, MKV, MP3, WAV, M4A, OGG
                            <br />
                            Up to 150 MB
                          </span>
                        </>
                      )}
                    </div>
                  ) : (
                    <div className="youtube-field">
                      <label htmlFor="youtube-url">YouTube video link</label>
                      <div className="youtube-input">
                        <Youtube size={20} />
                        <input
                          id="youtube-url"
                          ref={urlInput}
                          type="url"
                          value={youtube}
                          autoComplete="off"
                          placeholder="https://www.youtube.com/watch?v=…"
                          onChange={(event) => setYoutube(event.target.value)}
                          aria-invalid={!!error}
                          aria-describedby={
                            error ? "upload-error" : "youtube-help"
                          }
                        />
                      </div>
                      <p id="youtube-help">
                        Paste a public video link. If YouTube blocks the
                        download, upload the video or audio file instead.
                      </p>
                    </div>
                  )}
                  <div className="upload-settings">
                    <label className="language-field" htmlFor="video-language">
                      <span>Recording language</span>
                      <select
                        id="video-language"
                        value={language}
                        onChange={(event) => setLanguage(event.target.value)}
                      >
                        <option value="english">English</option>
                        <option value="hinglish">Hinglish</option>
                      </select>
                    </label>
                    <button type="submit" className="analyze-button">
                      Analyze video
                      <ArrowUpRight size={17} />
                    </button>
                  </div>
                  {source === "youtube" && (
                    <a className="youtube-local-shortcut" href={`/youtube/`}>
                      <span>
                        <Youtube size={17} />
                        <span>
                          Prefer running YouTube links locally?
                          <small>
                            Get the code and follow the setup guide.
                          </small>
                        </span>
                      </span>
                      <ArrowUpRight size={18} />
                    </a>
                  )}
                  {error && (
                    <p className="upload-error" id="upload-error" role="alert">
                      <AlertCircle size={16} />
                      <span>{error}</span>
                    </p>
                  )}
                </form>
                <div className="walkthrough-prompt">
                  <Sparkles size={15} />
                  <span>
                    Curious how it feels? Take the field-notes walkthrough.
                  </span>
                  <button type="button" onClick={openWalkthrough}>
                    Open walkthrough
                    <ArrowRight size={14} />
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </main>
      </div>
      <AnimatePresence>
        {toast && (
          <motion.div
            className="studio-toast"
            key="toast"
            role="status"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
          >
            <Check size={15} />
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
