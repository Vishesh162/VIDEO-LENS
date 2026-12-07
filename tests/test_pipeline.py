"""Keep real note/chat composition while replacing audio and model providers."""

import unittest
from unittest.mock import patch
from langchain_core.runnables import RunnableLambda
from backend.processing.pipeline import run_pipeline


class PipelineTests(unittest.TestCase):
    def test_recording_becomes_notes_and_a_working_chat_chain(self):
        transcript = (
            "Priya will send the report on Friday. The team chose the smaller design."
        )
        model = RunnableLambda(lambda prompt: "Fixture response.")
        with (
            patch(
                "backend.processing.pipeline.process_input", return_value=["chunk.wav"]
            ),
            patch(
                "backend.processing.pipeline.transcribe_all", return_value=transcript
            ),
            patch("backend.processing.llm.get_llm", return_value=model),
            patch("backend.processing.notes.get_llm", return_value=model),
            patch("backend.processing.rag_engine.get_llm", return_value=model),
            patch.dict("os.environ", {"RAG_BACKEND": "memory"}),
        ):
            result = run_pipeline("recording.mp4")
            self.assertEqual(result["transcript"], transcript)
            for name in (
                "title",
                "summary",
                "action_items",
                "key_decisions",
                "open_questions",
            ):
                self.assertEqual(result[name], "Fixture response.")
            self.assertEqual(
                result["rag_chain"].invoke("Who will send the report?"),
                "Fixture response.",
            )
