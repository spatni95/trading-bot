import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect


router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            await websocket.send_json(
                {
                    "type": "heartbeat",
                    "symbol": "SPY",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "message": "Live market feed is not connected yet.",
                }
            )
            await asyncio.sleep(5)
    except WebSocketDisconnect:
        return
