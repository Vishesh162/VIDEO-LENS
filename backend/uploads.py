"""Validate request bodies and save recordings without buffering them in RAM."""

import asyncio
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import HTTPException, Request
from python_multipart.multipart import parse_options_header
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.requests import ClientDisconnect

MAX_FILE_BYTES = 150 * 1024 * 1024
EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv", ".mp3", ".wav", ".m4a", ".ogg"}


def youtube_url(value: str) -> str:
    parsed = urlparse(value.strip())
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Paste a valid HTTPS YouTube video link.")
    if host not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        raise ValueError("Use a YouTube video link.")
    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
    else:
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        if not video_id:
            match = re.match(r"^/(?:shorts|embed|live)/([^/]+)", parsed.path)
            video_id = match.group(1) if match else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("This link doesn’t contain a valid YouTube video ID.")
    return f"https://www.youtube.com/watch?v={video_id}"


async def body_chunks(request: Request, limit: int, *, upload: bool = False):
    try:
        length = int(request.headers.get("Content-Length", "0"))
    except ValueError as error:
        if upload:
            raise HTTPException(400, "The upload has an invalid size.") from error
        raise
    if length <= 0 or length > limit:
        if upload:
            raise HTTPException(413, "Choose a recording no larger than 150 MB.")
        raise ValueError("The request is too large or empty.")
    received = 0
    stream = request.stream()
    try:
        while True:
            chunk = await asyncio.wait_for(anext(stream), timeout=120)
            received += len(chunk)
            if received > limit:
                if upload:
                    raise HTTPException(
                        413, "Choose a recording no larger than 150 MB."
                    )
                raise ValueError("The request is too large.")
            yield chunk
    except StopAsyncIteration:
        if received != length:
            raise HTTPException(400, "The upload was interrupted. Please try again.")
    except ClientDisconnect as error:
        raise HTTPException(
            400, "The upload was interrupted. Please try again."
        ) from error
    finally:
        await stream.aclose()


async def read_json(request: Request) -> dict:
    data = json.loads(b"".join([chunk async for chunk in body_chunks(request, 16_384)]))
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object.")
    return data


async def read_analysis_input(
    request: Request, folder: Path
) -> tuple[str, str, str, str]:
    content_type = request.headers.get("Content-Type", "")
    if content_type.startswith("application/json"):
        data = await read_json(request)
        if not isinstance(data.get("source"), str):
            raise ValueError("Paste a YouTube video link.")
        source = youtube_url(data["source"])
        language = data.get("language", "english")
        kind, name = "youtube", "YouTube recording"
    elif content_type.startswith("multipart/form-data"):
        source, name, language = await save_recording(request, folder)
        kind = "file"
    else:
        raise ValueError("Send a recording or a YouTube video link.")
    if language not in {"english", "hinglish"}:
        raise ValueError("Choose English or Hinglish.")
    return source, language, kind, name


class RecordingParser(MultiPartParser):
    """Keep the old header limits and reject unfinished multipart messages."""

    complete = False

    def on_part_begin(self) -> None:
        super().on_part_begin()
        self.header_bytes = 0

    def on_header_field(self, data, start, end) -> None:
        self.header_bytes += end - start
        if self.header_bytes > 8192:
            raise MultiPartException("The upload headers are too large.")
        super().on_header_field(data, start, end)

    def on_header_value(self, data, start, end) -> None:
        self.header_bytes += end - start
        if self.header_bytes > 8192:
            raise MultiPartException("The upload headers are too large.")
        super().on_header_value(data, start, end)

    def on_header_end(self) -> None:
        key = self._current_partial_header_name.lower()
        if any(name == key for name, _ in self._current_part.item_headers):
            raise MultiPartException("The upload contains duplicate headers.")
        super().on_header_end()

    def on_end(self) -> None:
        self.complete = True

    async def parse(self):
        try:
            form = await super().parse()
            if not self.complete:
                raise MultiPartException("The recording upload is incomplete or empty.")
            return form
        finally:
            if not self.complete:
                for file in self._files_to_close_on_error:
                    file.close()


async def save_recording(request: Request, folder: Path) -> tuple[str, str, str]:
    content_type = request.headers.get("Content-Type", "")
    _, options = parse_options_header(content_type)
    if not 1 <= len(options.get(b"boundary", b"")) <= 200:
        raise HTTPException(400, "The upload has an invalid multipart boundary.")
    parser = RecordingParser(
        request.headers,
        body_chunks(request, MAX_FILE_BYTES + 65536, upload=True),
        max_files=1,
        max_fields=1,
        max_part_size=128,
    )
    try:
        form = await parser.parse()
    except MultiPartException as error:
        raise HTTPException(400, str(error)) from error
    try:
        items = form.multi_items()
        if len({key for key, _ in items}) != len(items) or set(form) - {
            "file",
            "language",
        }:
            raise HTTPException(
                400, "Send one recording and one optional recording language."
            )
        recording = form.get("file")
        if not isinstance(recording, UploadFile) or not recording.size:
            raise HTTPException(400, "The recording upload is incomplete or empty.")
        name = Path((recording.filename or "").replace("\\", "/")).name
        suffix = Path(name).suffix.lower()
        if suffix not in EXTENSIONS:
            raise HTTPException(400, "Choose a supported video or audio recording.")
        if recording.size > MAX_FILE_BYTES:
            raise HTTPException(413, "Choose a recording no larger than 150 MB.")
        language = form.get("language", "english")
        if not isinstance(language, str) or language.strip() not in {
            "english",
            "hinglish",
        }:
            raise HTTPException(400, "Choose English or Hinglish.")
        folder.mkdir(parents=True, exist_ok=True)
        source = folder / f"recording{suffix}"
        with source.open("wb") as output:
            while chunk := await recording.read(65536):
                output.write(chunk)
        return str(source), name, language.strip()
    finally:
        await form.close()
