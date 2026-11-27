"""Local-only WebSocket companion bridge for the character brain."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from .brain import ChatBrain
from .config import ConfigurationError, load_settings

HOST = "127.0.0.1"
PORT = 8765
MAX_MESSAGE_LENGTH = 2_000
ALLOWED_ORIGINS = {
    f"http://127.0.0.1:{PORT}",
    f"http://localhost:{PORT}",
}

app = FastAPI(
    title="deepseek-in-roblox local companion",
    docs_url=None,
    redoc_url=None,
)
_brain: ChatBrain | None = None
_brain_lock = asyncio.Lock()
_UI_PATH = Path(__file__).parent / "static" / "index.html"


@app.get("/", response_class=HTMLResponse)
async def home() -> HTMLResponse:
    """Serve the local companion chat page."""
    try:
        html = _UI_PATH.read_text(encoding="utf-8")
    except OSError:
        return HTMLResponse(
            "<h1>chat interface missing</h1>"
            "<p>reinstall or pull the latest repository files.</p>",
            status_code=500,
        )
    return HTMLResponse(html)


@app.get("/health")
async def health() -> dict[str, str]:
    """Simple local status endpoint. Does not expose credentials."""
    return {
        "status": "ok" if _brain is not None else "not_initialized",
        "service": "deepseek-in-roblox",
    }


@app.websocket("/ws")
async def chat_socket(websocket: WebSocket) -> None:
    """Exchange JSON chat events with the local browser interface."""
    origin = websocket.headers.get("origin")
    if origin and origin not in ALLOWED_ORIGINS:
        await websocket.close(code=1008)
        return

    if _brain is None:
        await websocket.close(code=1011)
        return

    await websocket.accept()
    last_message_at = 0.0

    try:
        while True:
            packet: Any = await websocket.receive_json()

            if not isinstance(packet, dict):
                await websocket.send_json({
                    "type": "error",
                    "message": "message packet must be a json object",
                })
                continue

            event_type = packet.get("type")

            if event_type == "reset":
                async with _brain_lock:
                    _brain.reset()
                await websocket.send_json({"type": "reset"})
                continue

            if event_type != "message":
                await websocket.send_json({
                    "type": "error",
                    "message": "unknown event type",
                })
                continue

            text = packet.get("text")
            if not isinstance(text, str):
                await websocket.send_json({
                    "type": "error",
                    "message": "message text must be a string",
                })
                continue

            text = text.strip()
            if not text:
                continue
            if len(text) > MAX_MESSAGE_LENGTH:
                await websocket.send_json({
                    "type": "error",
                    "message": f"messages are limited to {MAX_MESSAGE_LENGTH} characters",
                })
                continue

            now = asyncio.get_running_loop().time()
            if now - last_message_at < 0.75:
                await websocket.send_json({
                    "type": "error",
                    "message": "please wait a moment before sending another message",
                })
                continue
            last_message_at = now

            # One shared conversation is maintained for the single local user.
            async with _brain_lock:
                await websocket.send_json({"type": "start"})

                token_queue: asyncio.Queue[str] = asyncio.Queue()
                finished = asyncio.Event()
                outcome: dict[str, str] = {}
                loop = asyncio.get_running_loop()

                def collect_token(fragment: str) -> None:
                    loop.call_soon_threadsafe(token_queue.put_nowait, fragment)

                async def request_reply() -> None:
                    try:
                        outcome["reply"] = await asyncio.to_thread(
                            _brain.reply,
                            text,
                            collect_token,
                        )
                    except Exception as error:
                        outcome["error"] = (
                            f"{type(error).__name__}: {error}"
                        )
                    finally:
                        finished.set()

                worker = asyncio.create_task(request_reply())

                while not finished.is_set() or not token_queue.empty():
                    try:
                        fragment = await asyncio.wait_for(
                            token_queue.get(),
                            timeout=0.15,
                        )
                    except TimeoutError:
                        continue

                    await websocket.send_json({
                        "type": "token",
                        "text": fragment,
                    })

                await worker

                if "error" in outcome:
                    await websocket.send_json({
                        "type": "error",
                        "message": outcome["error"],
                    })
                else:
                    await websocket.send_json({"type": "done"})

    except WebSocketDisconnect:
        return


def main() -> None:
    """Start the companion server on loopback only."""
    global _brain

    try:
        settings = load_settings()
    except ConfigurationError as error:
        print(f"setup error: {error}")
        return

    _brain = ChatBrain(settings)

    import uvicorn

    print("deepseekgotfluffed1 / phase 2")
    print(f"local companion: http://{HOST}:{PORT}")
    print(f"model router: {settings.model}")
    print("local-only server. press ctrl+c to stop.")
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
