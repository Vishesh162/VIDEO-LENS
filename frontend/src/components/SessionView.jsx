import { useRef } from "react";
import { motion } from "motion/react";
import {
  Check,
  Copy,
  Download,
  FileVideo,
  ListTodo,
  MessageSquare,
} from "lucide-react";
import clsx from "clsx";
import { AssistantChat } from "./AssistantChat.jsx";
import { NotesPanel } from "./NotesPanel.jsx";
import { VideoPlayer } from "./VideoPlayer.jsx";
export function SessionView({
  session,
  media,
  chatActive,
  onChatChange,
  onCopyTranscript,
  onDownloadNotes,
}) {
  const video = useRef(null);
  const youtubeId =
    session.source_kind === "youtube" && session.source_url
      ? new URL(session.source_url).searchParams.get("v")
      : null;
  return (
    <motion.div
      className="session-workspace"
      key={session.id}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.15 }}
    >
      <div className="session-toolbar">
        <div className="session-toolbar-title">
          <h1>{session.title}</h1>
          <div className="session-meta">
            <span>
              {session.source_kind === "walkthrough"
                ? "Walkthrough"
                : session.source_kind === "youtube"
                  ? "YouTube video"
                  : "Your recording"}
            </span>
            <span aria-hidden="true">·</span>
            <span>
              {session.language === "hinglish"
                ? "Hinglish → English"
                : "English"}
            </span>
            <span aria-hidden="true">·</span>
            <span>
              <Check size={11} /> Notes ready
            </span>
          </div>
        </div>
        <div className="session-toolbar-actions">
          <button
            type="button"
            className="studio-text-button"
            onClick={onCopyTranscript}
            aria-label="Copy transcript"
          >
            <Copy size={14} />
            <span>Copy transcript</span>
          </button>
          <button
            type="button"
            className="studio-text-button"
            onClick={onDownloadNotes}
            aria-label="Download notes as PDF"
          >
            <Download size={14} />
            <span>Download PDF</span>
          </button>
        </div>
      </div>
      <div className="session-mobile-tabs">
        <button
          type="button"
          className={!chatActive ? "is-active" : ""}
          aria-pressed={!chatActive}
          onClick={() => onChatChange(false)}
        >
          <ListTodo size={15} />
          Video notes
        </button>
        <button
          type="button"
          className={chatActive ? "is-active" : ""}
          aria-pressed={chatActive}
          onClick={() => onChatChange(true)}
        >
          <MessageSquare size={15} />
          Ask the assistant
        </button>
      </div>
      <div className={clsx("session-columns", chatActive && "chat-is-active")}>
        <div className="session-document">
          <div className="session-video">
            {session.source_kind === "walkthrough" || media ? (
              <VideoPlayer
                src={
                  session.source_kind === "walkthrough"
                    ? "/media/field-notes.mp4"
                    : media
                }
                compact
                onReady={(element) => {
                  video.current = element;
                }}
              />
            ) : youtubeId ? (
              <iframe
                className="session-youtube"
                title="Your YouTube recording"
                src={`https://www.youtube-nocookie.com/embed/${youtubeId}`}
                allow="fullscreen; picture-in-picture"
                allowFullScreen
              />
            ) : (
              <div className="session-audio-placeholder">
                <FileVideo size={32} strokeWidth={1.3} />
              </div>
            )}
            <div className="session-video-info">
              <p>
                {session.source_kind === "walkthrough"
                  ? "The art of noticing"
                  : session.source_name}
              </p>
              <span>
                {session.source_kind === "walkthrough"
                  ? "Look closely. Keep the details."
                  : media || youtubeId
                    ? "Read along with your recording."
                    : "Download your PDF before leaving this page."}
              </span>
            </div>
          </div>
          <NotesPanel
            key={session.id}
            session={session}
            onSeek={(seconds) => {
              if (video.current) video.current.currentTime = seconds;
            }}
          />
        </div>
        <AssistantChat session={session} />
      </div>
    </motion.div>
  );
}
