# -*- coding: utf-8 -*-
"""Authenticated Localhost Loopback IPC Bridge (`127.0.0.1:<ephemeral_port>`) for 3D Viewport Plugins."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import secrets
import socket
import threading
from typing import Any, Callable, Dict, Optional, Set, Tuple
from urllib.parse import parse_qs, urlparse

_HAS_WEBSOCKETS = importlib.util.find_spec("websockets") is not None


class ViewportIpcBridge:
    """Bidirectional localhost WebSocket / JSONL IPC server for external 3D viewport plugins."""

    def __init__(
        self,
        on_command: Optional[Callable[[str, Dict[str, Any]], Optional[Dict[str, Any]]]] = None,
    ) -> None:
        self._on_command = on_command
        self.host = "127.0.0.1"
        self.port: int = 0
        self.token: str = secrets.token_urlsafe(24)
        self.transport: str = "websocket" if _HAS_WEBSOCKETS else "tcp-jsonl"
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._ws_clients: Set[Any] = set()
        self._ws_server: Any = None
        self._tcp_sock: Optional[socket.socket] = None
        self._tcp_clients: Set[socket.socket] = set()
        self._lock = threading.Lock()
        self._ready_evt = threading.Event()

    @property
    def endpoint_url(self) -> str:
        scheme = "ws" if self.transport == "websocket" else "tcp+jsonl"
        return f"{scheme}://{self.host}:{self.port}/viewport"

    @property
    def is_running(self) -> bool:
        return self._running and self.port > 0

    def connection_info(self) -> Dict[str, Any]:
        return {
            "running": self.is_running,
            "transport": self.transport,
            "host": self.host,
            "port": self.port,
            "endpoint": self.endpoint_url,
            "token": self.token,
        }

    def start(self, timeout: float = 5.0) -> bool:
        if self.is_running:
            return True
        self._ready_evt.clear()
        self._running = True
        target = self._run_ws_loop if self.transport == "websocket" else self._run_tcp_loop
        self._thread = threading.Thread(target=target, name="GmxGuiViewportIPC", daemon=True)
        self._thread.start()
        self._ready_evt.wait(timeout=timeout)
        return self.is_running

    def stop(self) -> None:
        self._running = False
        if self.transport == "websocket" and self._loop is not None:
            try:
                self._loop.call_soon_threadsafe(self._loop.stop)
            except Exception:
                pass
        if self._tcp_sock is not None:
            try:
                self._tcp_sock.close()
            except Exception:
                pass
        with self._lock:
            for c in list(self._tcp_clients):
                try:
                    c.close()
                except Exception:
                    pass
            self._tcp_clients.clear()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self.port = 0

    def broadcast_event(self, event_type: str, payload: Dict[str, Any]) -> int:
        if not self.is_running:
            return 0
        msg_text = json.dumps({"type": event_type, "payload": payload}, ensure_ascii=False)
        if self.transport == "websocket" and self._loop is not None:
            fut = asyncio.run_coroutine_threadsafe(self._async_ws_broadcast(msg_text), self._loop)
            try:
                return int(fut.result(timeout=2.0))
            except Exception:
                return 0
        return self._tcp_broadcast(msg_text)

    def _verify_token(self, candidate: Optional[str]) -> bool:
        if not candidate or not isinstance(candidate, str):
            return False
        raw = candidate.strip()
        if raw.lower().startswith("bearer "):
            raw = raw[7:].strip()
        return secrets.compare_digest(raw, self.token)

    def _is_allowed_origin(self, origin: Optional[str]) -> bool:
        if not origin:
            return True
        parsed = urlparse(origin)
        return parsed.hostname in {"127.0.0.1", "localhost"} or origin == "null"

    def _dispatch_incoming_json(self, raw_text: str, pre_authed: bool) -> Tuple[bool, Dict[str, Any]]:
        try:
            msg = json.loads(raw_text)
        except Exception:
            return pre_authed, {"ok": False, "error": "invalid_json"}
        if not isinstance(msg, dict):
            return pre_authed, {"ok": False, "error": "object_required"}

        authed = pre_authed or self._verify_token(msg.get("token"))
        if not authed:
            return False, {"ok": False, "error": "unauthorized"}

        cmd = str(msg.get("cmd") or msg.get("type") or "").strip()
        if cmd == "ping":
            return True, {"ok": True, "type": "pong"}
        if cmd == "auth":
            return True, {"ok": True, "type": "auth.ok"}

        payload = msg.get("payload") if isinstance(msg.get("payload"), dict) else {}
        if self._on_command is not None and cmd:
            try:
                res = self._on_command(cmd, payload) or {}
                return True, {"ok": True, "cmd": cmd, "result": res}
            except Exception as exc:
                return True, {"ok": False, "cmd": cmd, "error": str(exc)}
        return True, {"ok": True, "cmd": cmd}

    def _run_ws_loop(self) -> None:
        import websockets

        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)

        async def handler(ws: Any) -> None:
            req_headers = getattr(getattr(ws, "request", None), "headers", None) or getattr(ws, "request_headers", {})
            origin = req_headers.get("Origin") if hasattr(req_headers, "get") else None
            if not self._is_allowed_origin(origin):
                await ws.close(1008, "Forbidden Origin")
                return

            auth_hdr = req_headers.get("Authorization") if hasattr(req_headers, "get") else None
            path_str = getattr(getattr(ws, "request", None), "path", None) or getattr(ws, "path", "")
            qs_tok = parse_qs(urlparse(path_str).query).get("token", [""])[0]
            authed = self._verify_token(auth_hdr) or self._verify_token(qs_tok)
            if authed:
                self._ws_clients.add(ws)
            try:
                async for raw in ws:
                    text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
                    was_authed = authed
                    authed, resp = self._dispatch_incoming_json(text, authed)
                    if authed and not was_authed:
                        self._ws_clients.add(ws)
                    await ws.send(json.dumps(resp, ensure_ascii=False))
                    if not authed:
                        await ws.close(1008, "Unauthorized")
                        return
            except Exception:
                pass
            finally:
                self._ws_clients.discard(ws)

        async def serve_main() -> None:
            server = await websockets.serve(handler, self.host, 0)
            self._ws_server = server
            for sock in server.sockets:
                self.port = int(sock.getsockname()[1])
                break
            self._ready_evt.set()

        try:
            loop.run_until_complete(serve_main())
            loop.run_forever()
        except Exception:
            self._ready_evt.set()
        finally:
            try:
                if self._ws_server is not None:
                    self._ws_server.close()
                    loop.run_until_complete(self._ws_server.wait_closed())
            except Exception:
                pass
            loop.close()

    async def _async_ws_broadcast(self, msg_text: str) -> int:
        sent = 0
        for ws in list(self._ws_clients):
            try:
                await ws.send(msg_text)
                sent += 1
            except Exception:
                self._ws_clients.discard(ws)
        return sent

    def _run_tcp_loop(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, 0))
        srv.listen(8)
        srv.settimeout(0.5)
        self._tcp_sock = srv
        self.port = int(srv.getsockname()[1])
        self._ready_evt.set()
        while self._running:
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_tcp_client, args=(conn,), daemon=True).start()

    def _handle_tcp_client(self, conn: socket.socket) -> None:
        authed = False
        buf = b""
        try:
            while self._running:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    was_authed = authed
                    authed, resp = self._dispatch_incoming_json(line.decode("utf-8", errors="replace"), authed)
                    if authed and not was_authed:
                        with self._lock:
                            self._tcp_clients.add(conn)
                    conn.sendall((json.dumps(resp, ensure_ascii=False) + "\n").encode("utf-8"))
                    if not authed:
                        return
        except Exception:
            pass
        finally:
            with self._lock:
                self._tcp_clients.discard(conn)
            try:
                conn.close()
            except Exception:
                pass

    def _tcp_broadcast(self, msg_text: str) -> int:
        payload = (msg_text + "\n").encode("utf-8")
        sent = 0
        with self._lock:
            for c in list(self._tcp_clients):
                try:
                    c.sendall(payload)
                    sent += 1
                except Exception:
                    self._tcp_clients.discard(c)
        return sent
