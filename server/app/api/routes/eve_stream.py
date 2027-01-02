"""Eve chat SSE streaming endpoint - single responsibility: stream
stream_chat_with_eve events to the client as server-sent events."""

import asyncio
import json
import logging
import threading

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.api.routes.eve import invalidate_eve_cache
from app.core.auth import get_current_user
from app.core.errors import not_found
from app.schemas.eve import EveChatRequest
from app.services.eve import stream_chat_with_eve
from app.services.eve.live_runs import LiveRun, find_run, start_run
from app.services.eve.voice_fast import stream_voice_reply
from app.services.speech._shared import resolve_speech_preference

logger = logging.getLogger(__name__)

_SENTINEL = object()

router = APIRouter(prefix="/eve")

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def _run_producer_thread(target, loop, async_q):
    def post(item):
        loop.call_soon_threadsafe(async_q.put_nowait, item)

    def run():
        try:
            for item in target():
                post(item)
        except Exception as error:
            logger.error("[Eve SSE Producer] Unhandled error: %s: %s", type(error).__name__, error, exc_info=True)
            post(f"data: {json.dumps({'type': 'error', 'detail': 'Eve stream failed unexpectedly.'})}\n\n")
        finally:
            post(_SENTINEL)

    threading.Thread(target=run, daemon=True).start()


async def _consume_queue(async_q):
    while True:
        item = await async_q.get()
        if item is _SENTINEL:
            break
        yield item
    yield "data: [DONE]\n\n"


def _run_response(run: LiveRun, after: int = 0) -> StreamingResponse:
    async def frames():
        async for event in run.follow(after):
            yield f"data: {json.dumps(event, default=str)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(frames(), media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/chat/stream")
async def chat_stream(
    payload: EveChatRequest,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    model_choice = (payload.provider, payload.model) if payload.provider or payload.model else ()
    messages = [item.model_dump(exclude_unset=True) for item in payload.messages]
    options = {"skill_id": payload.skill_id} if payload.skill_id else {}
    if payload.temporary:
        options["temporary"] = True
    if payload.page_context:
        options["page_context"] = payload.page_context.model_dump(exclude_none=True)
    stream = stream_chat_with_eve(database, user, messages, payload.session_id, *model_choice, **options)
    return _run_response(start_run(user["uid"], stream, lambda: invalidate_eve_cache(user["uid"])))


@router.get("/chat/stream/{session_id}")
async def resume_chat_stream(
    session_id: str,
    after: int = Query(default=0, ge=0),
    user: dict = Depends(get_current_user),
):
    """Rejoin a reply in progress. ``after`` skips events the client already has, and
    also reaches replies that ended moments ago."""
    run = find_run(user["uid"], session_id, include_finished=after > 0)
    if run is None:
        raise not_found("No reply in progress for this chat.")
    return _run_response(run, after)


@router.post("/chat/stream/{session_id}/stop", status_code=status.HTTP_204_NO_CONTENT)
async def stop_chat_stream(session_id: str, user: dict = Depends(get_current_user)):
    run = find_run(user["uid"], session_id)
    if run is not None:
        run.request_stop()


@router.post("/voice/stream")
async def voice_stream(
    payload: EveChatRequest,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    last_message = next((m.content for m in reversed(payload.messages) if m.role == "user"), "")
    speech = await asyncio.to_thread(resolve_speech_preference, database, user["uid"])
    session_id = payload.session_id
    tts_provider = speech.get("tts_provider")
    tts_voice = speech.get("tts_voice")
    loop = asyncio.get_event_loop()
    async_q: asyncio.Queue = asyncio.Queue()

    def _iter_events():
        for event in stream_voice_reply(
            database, user, last_message,
            session_id=session_id, tts_provider=tts_provider, tts_voice=tts_voice,
        ):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    _run_producer_thread(_iter_events, loop, async_q)
    return StreamingResponse(_consume_queue(async_q), media_type="text/event-stream", headers=SSE_HEADERS)
