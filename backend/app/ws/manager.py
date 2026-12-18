# HSC Borsa Analiz - WebSocket Connection Manager
# Implements sequence tracking, broadcast, and ack protocol per protocol.dart
import asyncio
import json
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Any, Callable, Awaitable

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


@dataclass
class BroadcastMessage:
    seq: int
    action: str
    target: str
    live_allowed: bool = False
    payload: Optional[Dict[str, Any]] = None


@dataclass
class AckMessage:
    seq: int
    status: str  # "done" | "pending"
    effect: str
    live_allowed: bool = False


@dataclass
class ClientState:
    device: str
    last_seen_seq: int = 0
    connected_at: datetime = field(default_factory=datetime.utcnow)
    pending_acks: Dict[int, BroadcastMessage] = field(default_factory=dict)
    message_queue: asyncio.Queue = field(default_factory=asyncio.Queue)


class SequenceTracker:
    """
    Tracks sequence numbers per device for exactly-once delivery.
    Mirrors the Dart SequenceTracker in protocol.dart
    """

    def __init__(self):
        self._applied: Dict[str, int] = {}  # device -> last_seen_seq
        self._events: List[BroadcastMessage] = []

    def publish(self, event: BroadcastMessage) -> None:
        """Publish a new broadcast event."""
        self._events.append(event)

    def catch_up(self, device: str) -> List[BroadcastMessage]:
        """Get events that the device hasn't seen yet."""
        seen = self._applied.get(device, 0)
        return [e for e in self._events if e.seq > seen]

    def apply(
        self, device: str, seq: int, effect_ok: bool
    ) -> Dict[str, Any]:
        """
        Apply an ack from device.
        Returns dict with ok, applied, duplicate, last_seen_seq, reason.
        """
        seen = self._applied.get(device, 0)

        if seq <= seen:
            return {
                "ok": True,
                "duplicate": True,
                "last_seen_seq": seen,
            }

        if seq != seen + 1:
            return {
                "ok": False,
                "reason": "sira_atlanmasin",
                "last_seen_seq": seen,
            }

        if not effect_ok:
            return {
                "ok": True,
                "applied": False,
                "last_seen_seq": seen,
                "reason": "etki_basarisiz_seq_ilerlemez",
            }

        self._applied[device] = seq
        return {"ok": True, "applied": True, "last_seen_seq": seq}

    def last_seen(self, device: str) -> int:
        return self._applied.get(device, 0)


class ConnectionManager:
    """
    Manages WebSocket connections with sequence tracking and offline queue.
    """

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}  # device -> websocket
        self.client_states: Dict[str, ClientState] = {}
        self.sequence_tracker = SequenceTracker()
        self._broadcast_lock = asyncio.Lock()
        self._seq_counter = 0
        self._command_handlers: Dict[str, Callable[[str, Dict], Awaitable[bool]]] = {}
        self._shutdown = False

    def register_command_handler(
        self, action: str, handler: Callable[[str, Dict], Awaitable[bool]]
    ) -> None:
        """Register a handler for a specific command action."""
        self._command_handlers[action] = handler

    def _next_seq(self) -> int:
        self._seq_counter += 1
        return self._seq_counter

    async def connect(self, websocket: WebSocket, device: str) -> None:
        """Accept connection and initialize client state."""
        await websocket.accept()
        self.active_connections[device] = websocket

        if device not in self.client_states:
            self.client_states[device] = ClientState(device=device)

        state = self.client_states[device]
        state.connected_at = datetime.now(timezone.utc)

        # Send catch-up messages
        catchup = self.sequence_tracker.catch_up(device)
        for msg in catchup:
            await self._send_broadcast(device, msg)

        logger.info(f"Device {device} connected. Catch-up: {len(catchup)} messages")

    def disconnect(self, device: str) -> None:
        """Clean up on disconnect."""
        self.active_connections.pop(device, None)
        if device in self.client_states:
            self.client_states[device].connected_at = datetime.now(timezone.utc)
        logger.info(f"Device {device} disconnected")

    async def _send_broadcast(self, device: str, msg: BroadcastMessage) -> bool:
        """Send a broadcast message to a specific device."""
        ws = self.active_connections.get(device)
        if not ws:
            return False

        try:
            payload = {
                "type": "broadcast",
                "seq": msg.seq,
                "payload": {
                    "action": msg.action,
                    "target": msg.target,
                },
                "live_allowed": msg.live_allowed,
            }
            if msg.payload:
                payload["payload"].update(msg.payload)

            await ws.send_text(json.dumps(payload))

            # Track pending ack
            state = self.client_states.get(device)
            if state:
                state.pending_acks[msg.seq] = msg

            return True
        except Exception as e:
            logger.error(f"Failed to send broadcast to {device}: {e}")
            return False

    async def broadcast(
        self,
        action: str,
        target: str,
        live_allowed: bool = False,
        payload: Optional[Dict[str, Any]] = None,
        exclude: Optional[Set[str]] = None,
    ) -> Dict[str, bool]:
        """Broadcast to all connected devices (or all except excluded)."""
        seq = self._next_seq()
        msg = BroadcastMessage(
            seq=seq,
            action=action,
            target=target,
            live_allowed=live_allowed,
            payload=payload,
        )

        self.sequence_tracker.publish(msg)

        results = {}
        exclude = exclude or set()

        for device in list(self.active_connections.keys()):
            if device in exclude:
                results[device] = False
                continue
            results[device] = await self._send_broadcast(device, msg)

        return results

    async def handle_message(self, device: str, data: str) -> None:
        """Process incoming message from device."""
        try:
            msg = json.loads(data)
        except json.JSONDecodeError:
            logger.warning(f"Invalid JSON from {device}: {data}")
            return

        msg_type = msg.get("type")

        if msg_type == "ack":
            await self._handle_ack(device, msg)
        elif msg_type == "command":
            await self._handle_command(device, msg)
        else:
            logger.debug(f"Unknown message type from {device}: {msg_type}")

    async def _handle_ack(self, device: str, msg: Dict) -> None:
        """Process acknowledgment from device."""
        seq = msg.get("seq", 0)
        status = msg.get("status", "pending")
        effect = msg.get("effect", "")
        live_allowed = msg.get("live_allowed", False)

        effect_ok = status == "done"

        # Update sequence tracker
        result = self.sequence_tracker.apply(device, seq, effect_ok)

        # Remove from pending
        state = self.client_states.get(device)
        if state:
            state.pending_acks.pop(seq, None)
            state.last_seen_seq = result.get("last_seen_seq", 0)

        logger.debug(f"ACK from {device}: seq={seq}, status={status}, result={result}")

        # If sequence gap detected, device will need to reconnect for catch-up
        if not result.get("ok", True):
            logger.warning(f"Sequence error from {device}: {result}")

    async def _handle_command(self, device: str, msg: Dict) -> None:
        """Process command from device."""
        payload = msg.get("payload", {})
        action = payload.get("action", "") or msg.get("action", "")
        target_device = payload.get("device", device)

        logger.info(f"Command from {device}: action={action}, target={target_device}")

        # Check if action is allowed (mirroring mobile isAllowed)
        allowed_actions = {
            "status_request",
            "focus_page",
            "pause_monitor",
            "fcm_token",  # cihaz bildirim token'ı (emir değil)
        }

        if action not in allowed_actions:
            logger.warning(f"Rejected unauthorized action from {device}: {action}")
            # Send error ack
            seq = msg.get("seq", 0)
            await self._send_ack(device, seq, "pending", "unauthorized_action")
            return

        # Execute registered handler
        handler = self._command_handlers.get(action)
        if handler:
            try:
                effect_ok = await handler(device, payload)
                seq = msg.get("seq", 0)
                await self._send_ack(device, seq, "done" if effect_ok else "pending", action)
            except Exception as e:
                logger.error(f"Handler error for {action}: {e}")
                seq = msg.get("seq", 0)
                await self._send_ack(device, seq, "pending", f"handler_error: {e}")
        else:
            # No handler - just ack
            seq = msg.get("seq", 0)
            await self._send_ack(device, seq, "done", action)

    async def _send_ack(self, device: str, seq: int, status: str, effect: str) -> None:
        """Send acknowledgment to device."""
        ws = self.active_connections.get(device)
        if not ws:
            return

        try:
            ack = {
                "type": "ack",
                "seq": seq,
                "status": status,
                "effect": effect,
                "live_allowed": False,
            }
            await ws.send_text(json.dumps(ack))
        except Exception as e:
            logger.error(f"Failed to send ACK to {device}: {e}")

    async def send_to_device(self, device: str, payload: Dict[str, Any]) -> bool:
        """Send arbitrary JSON to device."""
        ws = self.active_connections.get(device)
        if not ws:
            return False
        try:
            await ws.send_text(json.dumps(payload))
            return True
        except Exception:
            return False

    def get_connected_devices(self) -> List[str]:
        return list(self.active_connections.keys())

    def get_device_state(self, device: str) -> Optional[ClientState]:
        return self.client_states.get(device)

    def is_connected(self, device: str) -> bool:
        return device in self.active_connections

    async def shutdown(self) -> None:
        """Close all connections."""
        self._shutdown = True
        for device, ws in self.active_connections.items():
            try:
                await ws.close()
            except Exception:
                pass
        self.active_connections.clear()


# Global manager instance
manager = ConnectionManager()