"""Authenticated real-time WebSocket endpoint."""

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.core.websocket_manager import ws_manager
from app.database.session import get_db
from app.models.user import User

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/live")
async def live_updates_ws(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    role = user.role
    db.close()

    client = await ws_manager.connect(websocket, user_id=user_id, role=role)
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "payload": {"user_id": user_id, "role": role},
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(client)
    except Exception:
        await ws_manager.disconnect(client)
