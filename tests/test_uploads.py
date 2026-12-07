import io
import tempfile
import tracemalloc
import unittest
from pathlib import Path

from fastapi import HTTPException, Request
from backend.uploads import save_recording
from unittest.mock import patch

READ_BYTES = 64 * 1024


BOUNDARY = "video-assistant-stream-test"
CONTENT_TYPE = f"multipart/form-data; boundary={BOUNDARY}"
PREFIX = (
    f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="file"; '
    'filename="../meeting.mp4"\r\nContent-Type: video/mp4\r\n\r\n'
).encode()
SUFFIX = (
    f'\r\n--{BOUNDARY}\r\nContent-Disposition: form-data; name="language"\r\n\r\n'
    f"english\r\n--{BOUNDARY}--\r\n"
).encode()
LIMIT = 150 * 1024 * 1024


class GeneratedUpload:
    """Generate a large recording without keeping it in test-process memory."""

    def __init__(self, size):
        self.size = size
        self.length = len(PREFIX) + size + len(SUFFIX)
        self.position = 0
        self.largest_read = 0

    def read(self, size):
        assert 0 < size <= READ_BYTES, "Upload attempted an unbounded read"
        self.largest_read = max(size, self.largest_read)
        pieces = []
        while size and self.position < self.length:
            if self.position < len(PREFIX):
                chunk = PREFIX[self.position : self.position + size]
            elif self.position < len(PREFIX) + self.size:
                chunk = b"x" * min(size, len(PREFIX) + self.size - self.position)
            else:
                start = self.position - len(PREFIX) - self.size
                chunk = SUFFIX[start : start + size]
            pieces.append(chunk)
            size -= len(chunk)
            self.position += len(chunk)
        return b"".join(pieces)


def upload_request(stream, length):
    async def receive():
        chunk = stream.read(READ_BYTES)
        return {"type": "http.request", "body": chunk, "more_body": bool(chunk)}

    return Request(
        {
            "type": "http",
            "headers": [
                (b"content-type", CONTENT_TYPE.encode()),
                (b"content-length", str(length).encode()),
            ],
        },
        receive,
    )


class StreamingUploadTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_150_mb_recording_is_written_with_bounded_memory(self):
        upload = GeneratedUpload(LIMIT)
        with tempfile.TemporaryDirectory() as folder:
            tracemalloc.start()
            try:
                source, name, language = await save_recording(
                    upload_request(upload, upload.length), Path(folder)
                )
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertEqual(Path(source).stat().st_size, LIMIT)
            self.assertEqual(name, "meeting.mp4")
            self.assertEqual(language, "english")
        self.assertLess(
            peak, 4 * 1024 * 1024, "Parser buffered a large fraction of the recording"
        )
        self.assertLessEqual(upload.largest_read, READ_BYTES)

    async def test_oversized_file_is_rejected_while_streaming(self):
        upload = GeneratedUpload(1025)
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("backend.uploads.MAX_FILE_BYTES", 1024),
            self.assertRaises(HTTPException) as caught,
        ):
            await save_recording(upload_request(upload, upload.length), Path(folder))
        self.assertEqual(caught.exception.status_code, 413)

    async def test_oversized_content_length_is_rejected_before_reading(self):
        upload = GeneratedUpload(LIMIT + READ_BYTES)
        with (
            tempfile.TemporaryDirectory() as folder,
            self.assertRaises(HTTPException) as caught,
        ):
            await save_recording(upload_request(upload, upload.length), Path(folder))
        self.assertEqual(caught.exception.status_code, 413)
        self.assertEqual(upload.position, 0)

    async def test_truncated_or_missing_ending_boundary_is_rejected(self):
        for body, length in (
            (PREFIX + b"audio", len(PREFIX) + 999),
            (PREFIX + b"audio", len(PREFIX) + 5),
        ):
            with self.subTest(length=length), tempfile.TemporaryDirectory() as folder:
                with self.assertRaises(HTTPException):
                    await save_recording(
                        upload_request(io.BytesIO(body), length), Path(folder)
                    )

    async def test_duplicate_recording_fields_are_rejected(self):
        body = PREFIX + b"first" + b"\r\n" + PREFIX + b"second" + SUFFIX
        with (
            tempfile.TemporaryDirectory() as folder,
            self.assertRaises(HTTPException) as caught,
        ):
            await save_recording(
                upload_request(io.BytesIO(body), len(body)), Path(folder)
            )
        self.assertEqual(caught.exception.status_code, 400)

    async def test_file_content_with_boundary_prefix_is_preserved(self):
        content = b"before\r\n--video-assistant-stream-test-not-a-boundary\x00after"
        body = PREFIX + content + SUFFIX
        with tempfile.TemporaryDirectory() as folder:
            source, _, _ = await save_recording(
                upload_request(io.BytesIO(body), len(body)), Path(folder)
            )
            self.assertEqual(Path(source).read_bytes(), content)


if __name__ == "__main__":
    unittest.main()
