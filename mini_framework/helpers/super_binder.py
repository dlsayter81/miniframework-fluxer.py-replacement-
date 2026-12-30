from __future__ import annotations

import ctypes
import json
from typing import Any
from urllib.parse import quote

from .super_path_scopes import super_bin_path


class SuperLibs:
    def __init__(
        self,
        gateway_lib: ctypes.CDLL | None = None,
        json_lib: ctypes.CDLL | None = None,
        http_lib: ctypes.CDLL | None = None,
        time_lib: ctypes.CDLL | None = None,
        console_lib: ctypes.CDLL | None = None,
    ):
        self.gateway_lib = gateway_lib
        self.json_lib = json_lib
        self.http_lib = http_lib
        self.time_lib = time_lib
        self.console_lib = console_lib

    # ---------------------------------------------------------
    # Console & Startup Logging Helpers (mf_console_logger)
    # ---------------------------------------------------------

    def log_super_bin(self, path: str) -> None:
        if self.console_lib is not None:
            self.console_lib.log_super_bin(path.encode("utf-8"))
            return
        print(f"Loaded super binary: {path}")

    def log_dll(self, path: str) -> None:
        if self.console_lib is not None:
            self.console_lib.log_dll(path.encode("utf-8"))
            return
        print(f"Loaded binary: {path}")

    def log_cog(self, name: str) -> None:
        if self.console_lib is not None:
            self.console_lib.log_cog(name.encode("utf-8"))
            return
        print(f"Loaded cog extension: {name}")

    def log_status(self, tag: str, msg: str) -> None:
        if self.console_lib is not None:
            self.console_lib.log_status(tag.encode("utf-8"), msg.encode("utf-8"))
            return
        print(f"[{tag}] {msg}")

    # ---------------------------------------------------------
    # Gateway & Command Helpers (mf_gateway_helper)
    # ---------------------------------------------------------

    def parse_gateway_envelope(self, raw_json: str) -> tuple[int, int | None, str | None]:
        if self.gateway_lib is not None:
            seq_out = ctypes.c_longlong(-1)
            event_buf = ctypes.create_string_buffer(64)
            op = int(
                self.gateway_lib.mf_parse_gateway_envelope(
                    raw_json.encode("utf-8"),
                    ctypes.byref(seq_out),
                    event_buf,
                    len(event_buf),
                )
            )
            if op >= 0:
                seq = int(seq_out.value) if seq_out.value >= 0 else None
                ev = event_buf.value.decode("utf-8") or None
                return op, seq, ev

        data = json.loads(raw_json)
        return int(data["op"]), data.get("s"), data.get("t")

    def parse_hello_interval(self, raw_json: str) -> int:
        if self.gateway_lib is not None:
            return int(self.gateway_lib.mf_parse_hello_interval(raw_json.encode("utf-8")))
        data = json.loads(raw_json)
        d = data.get("d") or {}
        return int(d.get("heartbeat_interval", 41250))

    def parse_invalid_session_resumable(self, raw_json: str) -> bool:
        if self.gateway_lib is not None:
            return bool(self.gateway_lib.mf_parse_invalid_session_resumable(raw_json.encode("utf-8")))
        data = json.loads(raw_json)
        return bool(data.get("d"))

    def parse_ready_session(self, raw_json: str) -> tuple[str | None, str | None]:
        if self.gateway_lib is not None:
            session_buf = ctypes.create_string_buffer(256)
            resume_buf = ctypes.create_string_buffer(512)
            ok = int(
                self.gateway_lib.mf_parse_ready_session(
                    raw_json.encode("utf-8"),
                    session_buf,
                    len(session_buf),
                    resume_buf,
                    len(resume_buf),
                )
            )
            if ok == 1:
                sid = session_buf.value.decode("utf-8") or None
                rurl = resume_buf.value.decode("utf-8") or None
                return sid, rurl
        data = json.loads(raw_json)
        d = data.get("d")
        if isinstance(d, dict):
            return d.get("session_id"), d.get("resume_gateway_url")
        return None, None

    def parse_dispatch_data(self, raw_json: str) -> dict[str, Any]:
        if self.gateway_lib is not None:
            raw_bytes = raw_json.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(raw_bytes) + 16)
            length = int(
                self.gateway_lib.mf_extract_dispatch_data_json(
                    raw_bytes,
                    out_buf,
                    len(out_buf),
                )
            )
            if length == 0:
                return {}
            if length > 0:
                parsed = json.loads(out_buf.value.decode("utf-8"))
                return parsed if isinstance(parsed, dict) else {}

        data = json.loads(raw_json)
        d = data.get("d")
        return d if isinstance(d, dict) else {}

    def build_heartbeat_payload(self, seq: int | None) -> str:
        if self.gateway_lib is not None:
            out_buf = ctypes.create_string_buffer(64)
            written = int(
                self.gateway_lib.mf_build_heartbeat_payload(
                    int(seq) if seq is not None else 0,
                    1 if seq is not None else 0,
                    out_buf,
                    len(out_buf),
                )
            )
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return json.dumps({"op": 1, "d": seq}, separators=(",", ":"))

    def build_identify_payload(
        self,
        token: str,
        intents: int,
        os_name: str = "windows",
        browser: str = "mini_framework",
        device: str = "mini_framework",
    ) -> str:
        if self.gateway_lib is not None:
            t_bytes = token.encode("utf-8")
            o_bytes = os_name.encode("utf-8")
            b_bytes = browser.encode("utf-8")
            d_bytes = device.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(t_bytes) * 6 + len(o_bytes) + len(b_bytes) + len(d_bytes) + 160)
            written = int(
                self.gateway_lib.mf_build_identify_payload(
                    t_bytes,
                    int(intents),
                    o_bytes,
                    b_bytes,
                    d_bytes,
                    out_buf,
                    len(out_buf),
                )
            )
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return json.dumps(
            {
                "op": 2,
                "d": {
                    "token": token,
                    "intents": int(intents),
                    "properties": {"os": os_name, "browser": browser, "device": device},
                },
            },
            separators=(",", ":"),
        )

    def build_resume_payload(self, token: str, session_id: str, seq: int) -> str:
        if self.gateway_lib is not None:
            t_bytes = token.encode("utf-8")
            s_bytes = session_id.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(t_bytes) * 6 + len(s_bytes) * 6 + 96)
            written = int(
                self.gateway_lib.mf_build_resume_payload(
                    t_bytes,
                    s_bytes,
                    int(seq),
                    out_buf,
                    len(out_buf),
                )
            )
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return json.dumps(
            {
                "op": 6,
                "d": {"token": token, "session_id": session_id, "seq": int(seq)},
            },
            separators=(",", ":"),
        )

    def split_command(self, content: str, prefix: str) -> tuple[str, str] | None:
        if self.gateway_lib is not None:
            cmd_buf = ctypes.create_string_buffer(64)
            args_buf = ctypes.create_string_buffer(4096)
            matched = int(
                self.gateway_lib.mf_split_command(
                    content.encode("utf-8"),
                    prefix.encode("utf-8"),
                    cmd_buf,
                    len(cmd_buf),
                    args_buf,
                    len(args_buf),
                )
            )
            if matched == 1:
                return cmd_buf.value.decode("utf-8"), args_buf.value.decode("utf-8")
            return None

        stripped = content.strip()
        if not stripped.startswith(prefix):
            return None
        rest = stripped[len(prefix) :].strip()
        if not rest:
            return None
        parts = rest.split(maxsplit=1)
        return parts[0].lower(), (parts[1] if len(parts) > 1 else "")

    def clamp_embed_color(self, color: int) -> int:
        if self.gateway_lib is not None:
            return int(self.gateway_lib.mf_clamp_embed_color(int(color)))
        return max(0, min(0xFFFFFF, int(color)))

    # ---------------------------------------------------------
    # JSON & REST Payload Helpers (mf_json_helper)
    # ---------------------------------------------------------

    def json_escape(self, text: str) -> str:
        if self.json_lib is not None:
            raw = text.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(raw) * 6 + 16)
            written = int(self.json_lib.mf_json_escape(raw, out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return json.dumps(text)[1:-1]

    def build_message_payload(
        self,
        content: str | None = None,
        embeds: list[Any] | None = None,
    ) -> str:
        embeds_str = ""
        if embeds:
            if self.http_lib is not None and not isinstance(embeds[0], dict):
                embeds_str = "[" + ",".join(self.build_embed_json(item) for item in embeds) + "]"
            else:
                raw_embeds = [item.to_dict() if hasattr(item, "to_dict") else item for item in embeds]
                embeds_str = json.dumps(raw_embeds, separators=(",", ":"))
        if self.json_lib is not None:
            c_bytes = content.encode("utf-8") if content else b""
            e_bytes = embeds_str.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(c_bytes) * 6 + len(e_bytes) + 64)
            written = int(
                self.json_lib.mf_build_message_payload(
                    c_bytes,
                    e_bytes,
                    out_buf,
                    len(out_buf),
                )
            )
            if written >= 0:
                return out_buf.value.decode("utf-8")

        payload: dict[str, Any] = {}
        if content:
            payload["content"] = content
        if embeds:
            payload["embeds"] = [item.to_dict() if hasattr(item, "to_dict") else item for item in embeds]
        return json.dumps(payload, separators=(",", ":"))

    def encode_reaction_emoji(self, emoji: str) -> str:
        if self.json_lib is not None:
            raw = emoji.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(raw) * 3 + 16)
            written = int(self.json_lib.mf_encode_reaction_emoji(raw, out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return emoji if ":" in emoji else quote(emoji, safe="")

    # ---------------------------------------------------------
    # HTTP & Embed Serialization Helpers (mf_http_helper)
    # ---------------------------------------------------------

    def resolve_bucket(self, method: str, path: str) -> str:
        if self.http_lib is not None:
            m_bytes = method.encode("utf-8")
            p_bytes = path.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(m_bytes) + len(p_bytes) + 32)
            written = int(self.http_lib.mf_resolve_bucket(m_bytes, p_bytes, out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return f"{method.upper()}:{path}"

    def url_encode(self, text: str) -> str:
        if self.http_lib is not None:
            raw = text.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(raw) * 3 + 16)
            written = int(self.http_lib.mf_url_encode(raw, out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return quote(text, safe="")

    def parse_retry_after(self, body_or_header: str, default_seconds: float = 1.0) -> float:
        if self.http_lib is not None:
            return float(
                self.http_lib.mf_parse_retry_after(
                    body_or_header.encode("utf-8"),
                    float(default_seconds),
                )
            )
        try:
            return max(0.05, float(body_or_header))
        except Exception:
            try:
                data = json.loads(body_or_header)
                return max(0.05, float(data.get("retry_after", default_seconds)))
            except Exception:
                return max(0.05, float(default_seconds))

    def build_create_dm_payload(self, recipient_id: int | str) -> str:
        rid = str(recipient_id)
        if self.http_lib is not None:
            r_bytes = rid.encode("utf-8")
            out_buf = ctypes.create_string_buffer(len(r_bytes) * 6 + 32)
            written = int(self.http_lib.mf_build_create_dm_payload(r_bytes, out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return json.dumps({"recipient_id": rid}, separators=(",", ":"))

    def build_embed_json(self, embed: Any) -> str:
        if isinstance(embed, dict):
            return json.dumps(embed, separators=(",", ":"))
        if self.http_lib is None:
            return json.dumps(embed.to_dict() if hasattr(embed, "to_dict") else embed, separators=(",", ":"))

        fields_json = ""
        fields = getattr(embed, "fields", None) or []
        if fields:
            parts: list[str] = []
            for f in fields:
                n_bytes = str(f.get("name", "")).encode("utf-8")
                v_bytes = str(f.get("value", "")).encode("utf-8")
                f_buf = ctypes.create_string_buffer(len(n_bytes) * 6 + len(v_bytes) * 6 + 64)
                w = int(
                    self.http_lib.mf_build_embed_field_json(
                        n_bytes,
                        v_bytes,
                        1 if f.get("inline") else 0,
                        f_buf,
                        len(f_buf),
                    )
                )
                if w >= 0:
                    parts.append(f_buf.value.decode("utf-8"))
                else:
                    parts.append(json.dumps(f, separators=(",", ":")))
            fields_json = "[" + ",".join(parts) + "]"

        def _opt_bytes(val: Any) -> bytes | None:
            return str(val).encode("utf-8") if val is not None else None

        footer = getattr(embed, "footer", None) or {}
        thumb = getattr(embed, "thumbnail", None) or {}
        img = getattr(embed, "image", None) or {}
        author = getattr(embed, "author", None) or {}

        title_b = _opt_bytes(getattr(embed, "title", None))
        desc_b = _opt_bytes(getattr(embed, "description", None))
        color_val = getattr(embed, "color", None)
        url_b = _opt_bytes(getattr(embed, "url", None))
        ts_b = _opt_bytes(getattr(embed, "timestamp", None))
        ft_b = _opt_bytes(footer.get("text")) if footer else None
        fi_b = _opt_bytes(footer.get("icon_url")) if footer else None
        th_b = _opt_bytes(thumb.get("url")) if thumb else None
        im_b = _opt_bytes(img.get("url")) if img else None
        an_b = _opt_bytes(author.get("name")) if author else None
        au_b = _opt_bytes(author.get("url")) if author else None
        ai_b = _opt_bytes(author.get("icon_url")) if author else None
        fl_b = fields_json.encode("utf-8") if fields_json else b""

        est_len = sum(
            len(b) * 6
            for b in (title_b, desc_b, url_b, ts_b, ft_b, fi_b, th_b, im_b, an_b, au_b, ai_b)
            if b
        ) + len(fl_b) + 256
        out_buf = ctypes.create_string_buffer(est_len)

        written = int(
            self.http_lib.mf_build_embed_json(
                title_b,
                desc_b,
                int(color_val) if color_val is not None else 0,
                1 if color_val is not None else 0,
                url_b,
                ts_b,
                ft_b,
                fi_b,
                th_b,
                im_b,
                an_b,
                au_b,
                ai_b,
                fl_b,
                out_buf,
                len(out_buf),
            )
        )
        if written >= 0:
            return out_buf.value.decode("utf-8")
        return json.dumps(embed.to_dict(), separators=(",", ":"))

    # ---------------------------------------------------------
    # Time & Snowflake Helpers (mf_time_utils)
    # ---------------------------------------------------------

    def now_unix_ms(self) -> int:
        if self.time_lib is not None:
            return int(self.time_lib.mf_now_unix_ms())
        import time
        return int(time.time() * 1000)

    def format_iso8601_utc(self, unix_ms: int) -> str:
        if self.time_lib is not None:
            out_buf = ctypes.create_string_buffer(32)
            written = int(self.time_lib.mf_format_iso8601_utc(int(unix_ms), out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        from datetime import datetime, timezone
        dt = datetime.fromtimestamp(unix_ms / 1000.0, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"

    def now_iso8601(self) -> str:
        if self.time_lib is not None:
            out_buf = ctypes.create_string_buffer(32)
            written = int(self.time_lib.mf_now_iso8601(out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        return self.format_iso8601_utc(self.now_unix_ms())

    def parse_iso8601_unix_ms(self, iso_str: str) -> int | None:
        if not iso_str:
            return None
        if self.time_lib is not None:
            ms = int(self.time_lib.mf_parse_iso8601_unix_ms(iso_str.encode("utf-8")))
            return ms if ms >= 0 else None
        from datetime import datetime
        try:
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            return int(dt.timestamp() * 1000)
        except ValueError:
            return None

    def snowflake_to_unix_ms(self, snowflake_id: int | str, epoch_ms: int = 1420070400000) -> int:
        sid = int(snowflake_id) if snowflake_id else 0
        if self.time_lib is not None:
            return int(self.time_lib.mf_snowflake_to_unix_ms(sid, int(epoch_ms)))
        if sid <= 0:
            return 0
        return (sid >> 22) + int(epoch_ms)

    def snowflake_to_iso8601(self, snowflake_id: int | str, epoch_ms: int = 1420070400000) -> str | None:
        sid = int(snowflake_id) if snowflake_id else 0
        if sid <= 0:
            return None
        if self.time_lib is not None:
            out_buf = ctypes.create_string_buffer(32)
            written = int(self.time_lib.mf_snowflake_to_iso8601(sid, int(epoch_ms), out_buf, len(out_buf)))
            if written >= 0:
                return out_buf.value.decode("utf-8")
        ms = self.snowflake_to_unix_ms(sid, epoch_ms)
        return self.format_iso8601_utc(ms) if ms > 0 else None


def _bind_console_lib(strict: bool) -> ctypes.CDLL | None:
    console_path = super_bin_path("startup_log_helper")
    if not console_path.exists():
        if strict:
            raise FileNotFoundError(f"Missing compiled super binary: {console_path}")
        return None

    console_lib = ctypes.CDLL(str(console_path))
    console_lib.log_super_bin.argtypes = [ctypes.c_char_p]
    console_lib.log_super_bin.restype = None
    console_lib.log_dll.argtypes = [ctypes.c_char_p]
    console_lib.log_dll.restype = None
    console_lib.log_cog.argtypes = [ctypes.c_char_p]
    console_lib.log_cog.restype = None
    console_lib.log_status.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    console_lib.log_status.restype = None
    return console_lib


def _bind_gateway_lib(strict: bool) -> ctypes.CDLL | None:
    gw_path = super_bin_path("mf_gateway_helper")
    if not gw_path.exists():
        if strict:
            raise FileNotFoundError(f"Missing compiled super binary: {gw_path}")
        return None

    gw_lib = ctypes.CDLL(str(gw_path))

    gw_lib.mf_parse_gateway_envelope.argtypes = [
        ctypes.c_char_p,
        ctypes.POINTER(ctypes.c_longlong),
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_parse_gateway_envelope.restype = ctypes.c_int

    gw_lib.mf_split_command.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_split_command.restype = ctypes.c_int

    gw_lib.mf_clamp_embed_color.argtypes = [ctypes.c_longlong]
    gw_lib.mf_clamp_embed_color.restype = ctypes.c_int

    gw_lib.mf_parse_hello_interval.argtypes = [ctypes.c_char_p]
    gw_lib.mf_parse_hello_interval.restype = ctypes.c_longlong

    gw_lib.mf_parse_invalid_session_resumable.argtypes = [ctypes.c_char_p]
    gw_lib.mf_parse_invalid_session_resumable.restype = ctypes.c_int

    gw_lib.mf_parse_ready_session.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_parse_ready_session.restype = ctypes.c_int

    gw_lib.mf_extract_dispatch_data_json.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_extract_dispatch_data_json.restype = ctypes.c_int

    gw_lib.mf_build_heartbeat_payload.argtypes = [
        ctypes.c_longlong,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_build_heartbeat_payload.restype = ctypes.c_int

    gw_lib.mf_build_identify_payload.argtypes = [
        ctypes.c_char_p,
        ctypes.c_longlong,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_build_identify_payload.restype = ctypes.c_int

    gw_lib.mf_build_resume_payload.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_longlong,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    gw_lib.mf_build_resume_payload.restype = ctypes.c_int

    return gw_lib


def _bind_json_lib(strict: bool) -> ctypes.CDLL | None:
    json_path = super_bin_path("mf_json_helper")
    if not json_path.exists():
        if strict:
            raise FileNotFoundError(f"Missing compiled super binary: {json_path}")
        return None

    json_lib = ctypes.CDLL(str(json_path))

    json_lib.mf_json_escape.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    json_lib.mf_json_escape.restype = ctypes.c_int

    json_lib.mf_build_message_payload.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    json_lib.mf_build_message_payload.restype = ctypes.c_int

    json_lib.mf_encode_reaction_emoji.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    json_lib.mf_encode_reaction_emoji.restype = ctypes.c_int

    return json_lib


def _bind_http_lib(strict: bool) -> ctypes.CDLL | None:
    http_path = super_bin_path("mf_http_helper")
    if not http_path.exists():
        if strict:
            raise FileNotFoundError(f"Missing compiled super binary: {http_path}")
        return None

    http_lib = ctypes.CDLL(str(http_path))

    http_lib.mf_resolve_bucket.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    http_lib.mf_resolve_bucket.restype = ctypes.c_int

    http_lib.mf_url_encode.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    http_lib.mf_url_encode.restype = ctypes.c_int

    http_lib.mf_parse_retry_after.argtypes = [
        ctypes.c_char_p,
        ctypes.c_double,
    ]
    http_lib.mf_parse_retry_after.restype = ctypes.c_double

    http_lib.mf_build_create_dm_payload.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    http_lib.mf_build_create_dm_payload.restype = ctypes.c_int

    http_lib.mf_build_embed_field_json.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    http_lib.mf_build_embed_field_json.restype = ctypes.c_int

    http_lib.mf_build_embed_json.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_longlong,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    http_lib.mf_build_embed_json.restype = ctypes.c_int

    return http_lib


def _bind_time_lib(strict: bool) -> ctypes.CDLL | None:
    time_path = super_bin_path("mf_time_utils")
    if not time_path.exists():
        if strict:
            raise FileNotFoundError(f"Missing compiled super binary: {time_path}")
        return None

    time_lib = ctypes.CDLL(str(time_path))

    time_lib.mf_now_unix_ms.argtypes = []
    time_lib.mf_now_unix_ms.restype = ctypes.c_longlong

    time_lib.mf_format_iso8601_utc.argtypes = [
        ctypes.c_longlong,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    time_lib.mf_format_iso8601_utc.restype = ctypes.c_int

    time_lib.mf_now_iso8601.argtypes = [
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    time_lib.mf_now_iso8601.restype = ctypes.c_int

    time_lib.mf_parse_iso8601_unix_ms.argtypes = [ctypes.c_char_p]
    time_lib.mf_parse_iso8601_unix_ms.restype = ctypes.c_longlong

    time_lib.mf_snowflake_to_unix_ms.argtypes = [
        ctypes.c_longlong,
        ctypes.c_longlong,
    ]
    time_lib.mf_snowflake_to_unix_ms.restype = ctypes.c_longlong

    time_lib.mf_snowflake_to_iso8601.argtypes = [
        ctypes.c_longlong,
        ctypes.c_longlong,
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    time_lib.mf_snowflake_to_iso8601.restype = ctypes.c_int

    return time_lib


def load_super_libs(*, strict: bool = False) -> SuperLibs:
    console_lib = _bind_console_lib(strict)
    return SuperLibs(
        gateway_lib=_bind_gateway_lib(strict),
        json_lib=_bind_json_lib(strict),
        http_lib=_bind_http_lib(strict),
        time_lib=_bind_time_lib(strict),
        console_lib=console_lib,
    )