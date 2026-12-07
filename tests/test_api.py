import json
import sys
import time
import types
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from backend import jobs as state
from backend.main import app
from backend.uploads import youtube_url


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def request(self, path, data=None, method=None, headers=None):
        response = self.client.request(
            method or ("POST" if data is not None else "GET"),
            path,
            content=data,
            headers=headers,
        )
        return (
            response.status_code,
            response.json() if response.content else {},
            response.headers,
        )

    def wait_job(self, job_id):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            _, job, _ = self.request(f"/api/jobs/{job_id}")
            if job["status"] in {"complete", "failed", "cancelled"}:
                return job
            time.sleep(0.025)
        self.fail("Fixture analysis did not finish")

    @staticmethod
    def pipeline(source, language, **options):
        options["on_stage"]("Reading the fixture")
        return {
            "title": "Fixture recording",
            "transcript": "The first observation is the light.",
            "summary": "Observe the light.",
            "action_items": "1. Record one observation.",
            "key_decisions": "1. Observe before interpreting.",
            "open_questions": "1. What changed?",
            "rag_chain": MagicMock(
                invoke=lambda question: f"{options['collection_name']}: {question}"
            ),
        }

    def test_health_and_local_origin(self):
        code, body, headers = self.request(
            "/api/health", headers={"Origin": "http://127.0.0.1:3000"}
        )
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "ready")
        self.assertEqual(
            headers["Access-Control-Allow-Origin"], "http://127.0.0.1:3000"
        )
        self.assertEqual(
            self.request(
                "/api/health", headers={"Origin": "https://unrelated.example"}
            )[0],
            403,
        )

    def test_youtube_validation(self):
        self.assertEqual(
            youtube_url("https://youtu.be/abcdefghijk?t=5"),
            "https://www.youtube.com/watch?v=abcdefghijk",
        )
        self.assertEqual(
            youtube_url("https://www.youtube.com/shorts/abcdefghijk"),
            "https://www.youtube.com/watch?v=abcdefghijk",
        )
        for invalid in (
            "http://youtube.com/watch?v=abcdefghijk",
            "https://youtube.com.evil.example/watch?v=abcdefghijk",
            "https://youtube.com@evil.example/watch?v=abcdefghijk",
            "https://www.youtube.com/playlist?list=abc",
            "file:///C:/private.mp4",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                youtube_url(invalid)

    def test_json_analysis_and_isolated_chat_sessions(self):
        module = types.ModuleType("backend.processing.pipeline")
        module.run_pipeline = MagicMock(side_effect=self.pipeline)
        with patch.dict(sys.modules, {"backend.processing.pipeline": module}):
            ids = []
            for _ in range(2):
                code, job, _ = self.request(
                    "/api/analyze",
                    json.dumps(
                        {
                            "source": "https://youtu.be/abcdefghijk",
                            "language": "english",
                        }
                    ).encode(),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(code, 202)
                result = self.wait_job(job["id"])
                self.assertEqual(result["status"], "complete")
                self.assertNotIn("_finished_at", result)
                self.assertNotIn("rag_chain", result["result"])
                ids.append(job["id"])
            self.assertNotEqual(ids[0], ids[1])
            for session_id in ids:
                code, reply, _ = self.request(
                    f"/api/sessions/{session_id}/chat",
                    b'{"question":"What changed?"}',
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(code, 200)
                self.assertIn(f"video-{session_id}", reply["answer"])
            collections = [
                call.kwargs["collection_name"]
                for call in module.run_pipeline.call_args_list
            ]
            self.assertEqual(len(set(collections)), 2)

    def test_file_upload_and_cleanup(self):
        boundary = "assistant-test-boundary"
        body = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="language"\r\n\r\nhinglish\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="../field-notes.mp4"\r\nContent-Type: video/mp4\r\n\r\n'
            ).encode()
            + b"fixture-video\r\n"
            + f"--{boundary}--\r\n".encode()
        )
        module = types.ModuleType("backend.processing.pipeline")
        module.run_pipeline = MagicMock(side_effect=self.pipeline)
        with patch.dict(sys.modules, {"backend.processing.pipeline": module}):
            code, job, _ = self.request(
                "/api/analyze",
                body,
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            )
            self.assertEqual(code, 202)
            result = self.wait_job(job["id"])
            self.assertEqual(result["status"], "complete")
            self.assertEqual(result["result"]["source_name"], "field-notes.mp4")
            self.assertEqual(result["result"]["language"], "hinglish")
            deadline = time.monotonic() + 2
            folder = state.UPLOAD_ROOT / job["id"]
            while folder.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertFalse(folder.exists())

    def test_incomplete_upload_cleans_partial_recording_and_releases_slot(self):
        boundary = "incomplete-upload-test"
        body = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="meeting.mp4"'
            "\r\nContent-Type: video/mp4\r\n\r\npartial recording with no ending boundary"
        ).encode()
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(state, "UPLOAD_ROOT", Path(folder)),
        ):
            code, reply, _ = self.request(
                "/api/analyze",
                body,
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            )
            self.assertEqual(code, 400)
            self.assertIn("incomplete", reply["error"])
            self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertTrue(state.upload_lock.acquire(blocking=False))
        state.upload_lock.release()

    def test_concurrent_upload_is_rejected_before_reading_large_body(self):
        state.upload_lock.acquire()
        try:
            code, reply, _ = self.request(
                "/api/analyze",
                b"not read",
                headers={"Content-Type": "multipart/form-data; boundary=test"},
            )
        finally:
            state.upload_lock.release()
        self.assertEqual(code, 429)
        self.assertIn("uploading", reply["error"])

    def test_invalid_input_expired_session_and_cancellation(self):
        code, _, _ = self.request(
            "/api/analyze",
            b'{"source":"https://unrelated.example/video"}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(code, 400)
        missing = uuid.uuid4().hex
        self.assertEqual(
            self.request(
                f"/api/sessions/{missing}/chat",
                b'{"question":"Why?"}',
                headers={"Content-Type": "application/json"},
            )[0],
            410,
        )
        with state.state_lock:
            state.jobs[missing] = {
                "id": missing,
                "status": "queued",
                "stage": "Waiting",
            }
        self.assertEqual(
            self.request(f"/api/jobs/{missing}", method="DELETE")[1]["status"],
            "cancelled",
        )

    def test_completed_sessions_expire_and_are_removed_from_public_status(self):
        job_id = uuid.uuid4().hex
        with state.state_lock:
            state.jobs[job_id] = {
                "id": job_id,
                "status": "complete",
                "stage": "Done",
                "result": {"id": job_id},
                "_finished_at": time.monotonic() - 2,
            }
            state.sessions[job_id] = object()
        with patch.object(state, "SESSION_TTL_SECONDS", 1):
            self.assertEqual(self.request(f"/api/jobs/{job_id}")[0], 404)
            self.assertNotIn(job_id, state.sessions)

    def test_public_youtube_download_failure_suggests_uploading_the_recording(self):
        module = types.ModuleType("backend.processing.pipeline")
        module.run_pipeline = MagicMock(
            side_effect=state.AudioProcessingError(
                "YouTube blocked the download from this cloud server. Try uploading the video or audio file instead."
            )
        )
        with patch.dict(sys.modules, {"backend.processing.pipeline": module}):
            _, job, _ = self.request(
                "/api/analyze",
                json.dumps(
                    {"source": "https://youtu.be/abcdefghijk", "language": "english"}
                ).encode(),
                headers={"Content-Type": "application/json"},
            )
            result = self.wait_job(job["id"])
        self.assertEqual(result["status"], "failed")
        self.assertIn("uploading", result["error"])
        self.assertNotIn("429", result["error"])

    def test_preflight_and_error_contract(self):
        origin = "http://127.0.0.1:3000"
        code, _, headers = self.request(
            "/api/analyze", method="OPTIONS", headers={"Origin": origin}
        )
        self.assertEqual(code, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], origin)
        self.assertEqual(
            self.request(
                "/api/analyze",
                method="OPTIONS",
                headers={"Origin": "https://unrelated.example"},
            )[0],
            403,
        )
        missing = uuid.uuid4().hex
        self.assertEqual(
            self.request(f"/api/jobs/{missing}")[1],
            {"error": "This analysis could not be found."},
        )
        for path in ("/unknown", "/api/jobs/invalid", "/api/health/"):
            code, body, headers = self.request(path)
            self.assertEqual(
                (code, body), (404, {"error": "This endpoint could not be found."})
            )
            self.assertEqual(headers["Cache-Control"], "no-store")

    def test_busy_worker_rejects_new_analysis(self):
        job_id = uuid.uuid4().hex
        state.jobs[job_id] = {
            "id": job_id,
            "status": "processing",
            "stage": "Listening",
        }
        try:
            code, body, _ = self.request(
                "/api/analyze",
                b'{"source":"https://youtu.be/abcdefghijk"}',
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(code, 429)
            self.assertIn("current recordings", body["error"])
        finally:
            state.jobs.pop(job_id, None)

    def test_same_host_and_configured_origins(self):
        with patch("backend.http.ALLOWED_ORIGINS", {"https://frontend.example"}):
            for origin, host in (
                ("https://frontend.example", "api.example"),
                ("https://video.example", "video.example"),
            ):
                code, _, headers = self.request(
                    "/api/health", headers={"Origin": origin, "Host": host}
                )
                self.assertEqual(code, 200)
                self.assertEqual(headers["Access-Control-Allow-Origin"], origin)

    def test_cancelled_worker_never_publishes_a_session(self):
        job_id = uuid.uuid4().hex
        state.jobs[job_id] = {
            "id": job_id,
            "status": "cancelled",
            "stage": "Analysis cancelled",
        }
        with tempfile.TemporaryDirectory() as folder:
            state.analyze_job(
                job_id,
                "unused",
                "english",
                "file",
                "recording.mp4",
                Path(folder) / job_id,
            )
        self.assertNotIn(job_id, state.sessions)
        self.assertEqual(state.jobs[job_id]["status"], "cancelled")

    def test_invalid_json_inputs_remain_400_instead_of_422(self):
        for data in (
            b"{",
            b"[]",
            b"{}",
            b'{"source":5}',
            b'{"source":"https://youtu.be/abcdefghijk","language":[]}',
        ):
            with self.subTest(data=data):
                code, body, _ = self.request(
                    "/api/analyze", data, headers={"Content-Type": "application/json"}
                )
                self.assertEqual(code, 400)
                self.assertIn("error", body)
        session_id = uuid.uuid4().hex
        for question in ("", " " * 3, "x" * 2001, 42):
            code, _, _ = self.request(
                f"/api/sessions/{session_id}/chat",
                json.dumps({"question": question}).encode(),
            )
            self.assertEqual(code, 400)

    def test_unexpected_chat_failure_is_safe_and_has_cors_headers(self):
        session_id = uuid.uuid4().hex
        state.sessions[session_id] = MagicMock(
            invoke=MagicMock(side_effect=RuntimeError("secret provider credential"))
        )
        try:
            code, body, headers = self.request(
                f"/api/sessions/{session_id}/chat",
                b'{"question":"Why?"}',
                headers={"Origin": "http://localhost:3000"},
            )
            self.assertEqual(code, 500)
            self.assertNotIn("secret", body["error"])
            self.assertEqual(
                headers["Access-Control-Allow-Origin"], "http://localhost:3000"
            )
        finally:
            state.sessions.pop(session_id, None)


if __name__ == "__main__":
    unittest.main()
