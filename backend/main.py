"""FastAPI entry point. Run from the project root: python -m backend.main."""

import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI
from backend import jobs as state
from backend.http import configure_http
from backend.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async def housekeeping():
        while True:
            await asyncio.sleep(60)
            state.expire_sessions()

    # One process and one analysis worker preserve the existing memory/queue behavior.
    app.state.executor = ThreadPoolExecutor(
        max_workers=1, thread_name_prefix="video-analysis"
    )
    cleanup = asyncio.create_task(housekeeping())
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup
        app.state.executor.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="Video Lens API", lifespan=lifespan, redirect_slashes=False)
configure_http(app)
app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    uvicorn.run(
        app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8001"))
    )
