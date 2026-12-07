"""Exercise real prompt composition with a fake model; no provider calls."""

import unittest
from unittest.mock import patch
from langchain_core.runnables import RunnableLambda
from backend.processing import notes, rag_engine


class OutputLanguageTests(unittest.TestCase):
    def setUp(self):
        self.prompts = []

        def capture(prompt):
            self.prompts.append(prompt.to_messages()[0].content)
            return "Fixture response."

        self.llm = RunnableLambda(capture)

    def assert_english_prompts(self, count):
        self.assertEqual(len(self.prompts), count)
        for prompt in self.prompts:
            self.assertIn("English", prompt)

    def test_partial_and_combined_summary_require_english(self):
        with patch("backend.processing.notes.get_llm", return_value=self.llm):
            self.assertEqual(notes.summarize("Ringkasan rapat."), "Fixture response.")
        self.assert_english_prompts(2)

    def test_title_requires_english(self):
        with patch("backend.processing.llm.get_llm", return_value=self.llm):
            self.assertEqual(
                notes.generate_title("Ringkasan rapat."), "Fixture response."
            )
        self.assert_english_prompts(1)

    def test_actions_decisions_and_questions_require_english(self):
        with patch("backend.processing.llm.get_llm", return_value=self.llm):
            result = notes.extract_notes("Ringkasan rapat.")
        self.assertEqual(
            result,
            dict.fromkeys(
                ("action_items", "key_decisions", "open_questions"), "Fixture response."
            ),
        )
        self.assert_english_prompts(3)

    def test_chat_defaults_to_english_and_allows_explicit_language_requests(self):
        retriever = RunnableLambda(lambda question: [])
        with (
            patch.object(rag_engine, "get_llm", return_value=self.llm),
            patch.object(rag_engine, "build_retriever", return_value=retriever),
        ):
            chain = rag_engine.build_rag_chain("Ringkasan rapat.")
            self.assertEqual(
                chain.invoke("What are the takeaways?"), "Fixture response."
            )
        self.assert_english_prompts(1)
        self.assertIn(
            "unless the user explicitly requests another language", self.prompts[0]
        )
