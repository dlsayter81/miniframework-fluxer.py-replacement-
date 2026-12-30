from __future__ import annotations

import asyncio
from typing import Any, Callable, Awaitable
import aiohttp

from . import DEFAULT_SUPER_LIBS
from .enums import GatewayCloseCode, GatewayOpcode
from .helpers import SuperLibs
from .http import MiniHTTPClient


class MiniGateway:
    """Minimal WebSocket gateway handling HELLO, HEARTBEAT, IDENTIFY, RESUME, and DISPATCH."""

    def __init__(
        self,
        http: MiniHTTPClient,
        intents: int,
        on_dispatch: Callable[[str, dict[str, Any]], Awaitable[None]],
        super_libs: SuperLibs | None = None,
    ):
        self._http = http
        self._intents = int(intents)
        self._on_dispatch = on_dispatch
        self._super_libs = super_libs if super_libs is not None else DEFAULT_SUPER_LIBS

        self._session: aiohttp.ClientSession | None = None
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._tasks: set[asyncio.Task[Any]] = set()

        self._sequence: int | None = None
        self._session_id: str | None = None
        self._resume_url: str | None = None
        self._heartbeat_interval: float = 41.25
        self._last_ack: bool = True
        self._closed: bool = False

    async def run(self) -> None:
        gateway_info = await self._http.get_gateway_bot()
        base_url = gateway_info["url"].rstrip("/")
        default_ws_url = f"{base_url}?v=1&encoding=json"

        self._session = aiohttp.ClientSession()
        self._closed = False

        try:
            while not self._closed:
                try:
                    await self._connect_once(default_ws_url)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    self._super_libs.log_status("MINI-GATEWAY", f"Connection interrupted ({exc}); reconnecting in 5s...")
                    await asyncio.sleep(5)
        finally:
            self._stop_heartbeat()
            if self._session and not self._session.closed:
                await self._session.close()

    async def _connect_once(self, default_ws_url: str) -> None:
        assert self._session is not None
        url = (
            f"{self._resume_url.rstrip('/')}?v=1&encoding=json"
            if self._resume_url and self._session_id
            else default_ws_url
        )

        self._ws = await self._session.ws_connect(url, max_msg_size=0)
        try:
            async for msg in self._ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    self._spawn(self._handle_raw_frame(msg.data))
                elif msg.type == aiohttp.WSMsgType.BINARY:
                    self._spawn(self._handle_raw_frame(msg.data.decode("utf-8")))
                elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING):
                    code = self._ws.close_code or 1000
                    self._handle_close_code(code)
                    break
        finally:
            self._stop_heartbeat()

    def _spawn(self, coro: Awaitable[Any]) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _handle_close_code(self, code: int) -> None:
        try:
            close_enum = GatewayCloseCode(code)
            if not close_enum.is_reconnectable:
                self._closed = True
                raise RuntimeError(f"Fatal Fluxer Gateway close code {code} ({close_enum.name})")
        except ValueError:
            pass

    async def _send_raw(self, raw_json: str) -> None:
        if self._ws is not None and not self._ws.closed:
            await self._ws.send_str(raw_json)

    def _start_heartbeat(self) -> None:
        self._stop_heartbeat()
        self._last_ack = True

        async def _hb_loop() -> None:
            try:
                while not self._closed and self._ws is not None and not self._ws.closed:
                    await asyncio.sleep(self._heartbeat_interval)
                    if not self._last_ack:
                        await self._ws.close(code=4000)
                        return
                    self._last_ack = False
                    await self._send_raw(self._super_libs.build_heartbeat_payload(self._sequence))
            except asyncio.CancelledError:
                return

        self._heartbeat_task = asyncio.create_task(_hb_loop())

    def _stop_heartbeat(self) -> None:
        if self._heartbeat_task and not self._heartbeat_task.done():
            self._heartbeat_task.cancel()
        self._heartbeat_task = None

    async def _identify_or_resume(self) -> None:
        if self._session_id and self._sequence is not None:
            await self._send_raw(
                self._super_libs.build_resume_payload(
                    self._http.token,
                    self._session_id,
                    self._sequence,
                )
            )
        else:
            await self._send_raw(
                self._super_libs.build_identify_payload(
                    self._http.token,
                    self._intents,
                )
            )

    async def _handle_raw_frame(self, raw_json: str) -> None:
        op, s, t = self._super_libs.parse_gateway_envelope(raw_json)

        if op == GatewayOpcode.HEARTBEAT_ACK:
            self._last_ack = True
            return

        if op == GatewayOpcode.HEARTBEAT:
            await self._send_raw(self._super_libs.build_heartbeat_payload(self._sequence))
            return

        if op == GatewayOpcode.RECONNECT:
            if self._ws and not self._ws.closed:
                await self._ws.close(code=4000)
            return

        if op == GatewayOpcode.HELLO:
            interval_ms = self._super_libs.parse_hello_interval(raw_json)
            self._heartbeat_interval = float(interval_ms) / 1000.0
            self._start_heartbeat()
            await self._identify_or_resume()

        elif op == GatewayOpcode.INVALID_SESSION:
            resumable = self._super_libs.parse_invalid_session_resumable(raw_json)
            if not resumable:
                self._session_id = None
                self._resume_url = None
                self._sequence = None
            await asyncio.sleep(2)
            if self._ws and not self._ws.closed:
                await self._ws.close(code=4000)

        elif op == GatewayOpcode.DISPATCH:
            if s is not None:
                self._sequence = int(s)
            if t == "READY":
                sid, rurl = self._super_libs.parse_ready_session(raw_json)
                if sid is not None:
                    self._session_id = sid
                if rurl is not None:
                    self._resume_url = rurl
            if t:
                d = self._super_libs.parse_dispatch_data(raw_json)
                await self._on_dispatch(t, d)

    async def close(self) -> None:
        self._closed = True
        self._stop_heartbeat()
        if self._ws and not self._ws.closed:
            await self._ws.close(code=1000)