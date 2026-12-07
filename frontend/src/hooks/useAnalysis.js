import { useEffect, useRef, useState } from "react";
import {
  awaitAnalysis,
  cancelAnalysis,
  startAnalysis,
} from "../services/api.js";
export function useAnalysis() {
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState("Preparing your recording");
  const [error, setError] = useState("");
  const abort = useRef(null);
  const jobId = useRef("");
  useEffect(() => () => abort.current?.abort(), []);
  async function analyze(input) {
    if (busy) return null;
    const controller = new AbortController();
    abort.current = controller;
    jobId.current = "";
    setBusy(true);
    setError("");
    setStage(
      input.file ? "Sending your recording" : "Opening the YouTube video",
    );
    try {
      const job = await startAnalysis(input, controller.signal);
      jobId.current = job.id;
      const result = await awaitAnalysis(job.id, controller.signal, setStage);
      return controller.signal.aborted ? null : result;
    } catch (caught) {
      if (!controller.signal.aborted) {
        setError(
          caught instanceof Error
            ? caught.message
            : "The recording couldn’t be analyzed. Please try again.",
        );
      }
      return null;
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  function cancel() {
    abort.current?.abort();
    if (jobId.current)
      void cancelAnalysis(jobId.current).catch(() => undefined);
    setBusy(false);
    setStage("");
  }
  return { busy, stage, error, setError, analyze, cancel };
}
