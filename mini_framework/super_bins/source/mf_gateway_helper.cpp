#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#ifdef _WIN32
#define MF_EXPORT extern "C" __declspec(dllexport)
#else
#define MF_EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {

void write_cstr(const std::string& src, char* out_buf, int out_cap) {
    if (!out_buf || out_cap <= 0) return;
    std::size_t n = src.size();
    if (n >= static_cast<std::size_t>(out_cap)) {
        n = static_cast<std::size_t>(out_cap - 1);
    }
    if (n > 0) {
        std::memcpy(out_buf, src.data(), n);
    }
    out_buf[n] = '\0';
}

const char* skip_ws(const char* p) {
    while (p && *p && std::isspace(static_cast<unsigned char>(*p))) {
        ++p;
    }
    return p;
}

const char* skip_json_string(const char* p) {
    if (!p || *p != '"') return p;
    ++p;
    while (*p) {
        if (*p == '\\') {
            ++p;
            if (*p) ++p;
        } else if (*p == '"') {
            return p + 1;
        } else {
            ++p;
        }
    }
    return p;
}

const char* skip_json_value(const char* p) {
    p = skip_ws(p);
    if (!p || !*p) return p;

    if (*p == '"') {
        return skip_json_string(p);
    }
    if (*p == '{' || *p == '[') {
        char open_ch = *p;
        char close_ch = (open_ch == '{') ? '}' : ']';
        int depth = 0;
        while (*p) {
            if (*p == '"') {
                p = skip_json_string(p);
                continue;
            }
            if (*p == open_ch) {
                ++depth;
            } else if (*p == close_ch) {
                --depth;
                if (depth == 0) {
                    return p + 1;
                }
            }
            ++p;
        }
        return p;
    }

    while (*p && *p != ',' && *p != '}' && *p != ']' &&
           !std::isspace(static_cast<unsigned char>(*p))) {
        ++p;
    }
    return p;
}

bool parse_json_string(const char* p, std::string& out, const char** end_out = nullptr) {
    p = skip_ws(p);
    if (!p || *p != '"') return false;
    ++p;
    out.clear();
    while (*p && *p != '"') {
        if (*p == '\\' && *(p + 1)) {
            ++p;
            switch (*p) {
                case '"':  out.push_back('"'); break;
                case '\\': out.push_back('\\'); break;
                case '/':  out.push_back('/'); break;
                case 'b':  out.push_back('\b'); break;
                case 'f':  out.push_back('\f'); break;
                case 'n':  out.push_back('\n'); break;
                case 'r':  out.push_back('\r'); break;
                case 't':  out.push_back('\t'); break;
                default:   out.push_back(*p); break;
            }
            ++p;
        } else {
            out.push_back(*p++);
        }
    }
    if (*p != '"') return false;
    if (end_out) *end_out = p + 1;
    return true;
}

// Finds a top-level key inside a JSON object `{ ... }` and returns a pointer
// to the start of its value (after `:`), or nullptr if not found.
const char* find_top_level_key(const char* json_obj, const char* key) {
    if (!json_obj || !key) return nullptr;
    const char* p = skip_ws(json_obj);
    if (*p != '{') return nullptr;
    ++p;

    std::size_t key_len = std::strlen(key);
    std::string cur_key;

    while (*p) {
        p = skip_ws(p);
        if (*p == '}') return nullptr;
        if (*p == ',') {
            ++p;
            continue;
        }
        if (*p != '"') return nullptr;

        const char* after_key = nullptr;
        if (!parse_json_string(p, cur_key, &after_key)) return nullptr;
        p = skip_ws(after_key);
        if (*p != ':') return nullptr;
        ++p;
        p = skip_ws(p);

        if (cur_key.size() == key_len && std::memcmp(cur_key.data(), key, key_len) == 0) {
            return p;
        }

        p = skip_json_value(p);
    }
    return nullptr;
}

bool extract_top_int(const char* json, const char* key, int64_t& out_val) {
    const char* p = find_top_level_key(json, key);
    if (!p || *p == 'n') return false;
    if (*p == '-' || std::isdigit(static_cast<unsigned char>(*p))) {
        char* endptr = nullptr;
        out_val = std::strtoll(p, &endptr, 10);
        return endptr != p;
    }
    return false;
}

bool extract_top_string(const char* json, const char* key, std::string& out_str) {
    const char* p = find_top_level_key(json, key);
    if (!p || *p == 'n') return false;
    return parse_json_string(p, out_str);
}

void append_escaped_json(std::string& out, const char* src) {
    if (!src) return;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(src);
    char unicode_buf[8];
    while (*p) {
        unsigned char c = *p++;
        switch (c) {
            case '"':  out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b";  break;
            case '\f': out += "\\f";  break;
            case '\n': out += "\\n";  break;
            case '\r': out += "\\r";  break;
            case '\t': out += "\\t";  break;
            default:
                if (c < 0x20) {
                    std::snprintf(unicode_buf, sizeof(unicode_buf), "\\u%04x", static_cast<unsigned int>(c));
                    out += unicode_buf;
                } else {
                    out.push_back(static_cast<char>(c));
                }
                break;
        }
    }
}

int write_checked_cstr(const std::string& src, char* out_buf, int out_cap) {
    if (!out_buf || out_cap <= 0) return -1;
    if (src.size() >= static_cast<std::size_t>(out_cap)) {
        out_buf[0] = '\0';
        return -1;
    }
    std::memcpy(out_buf, src.data(), src.size());
    out_buf[src.size()] = '\0';
    return static_cast<int>(src.size());
}

} // namespace

// Parses gateway envelope metadata in a single C++ pass:
// Returns opcode (>= 0) on success, -1 on error.
// Writes sequence into *out_seq (-1 if null) and event name into out_event_type.
MF_EXPORT int mf_parse_gateway_envelope(
    const char* raw_json,
    int64_t* out_seq,
    char* out_event_type,
    int event_buf_cap
) {
    if (out_seq) *out_seq = -1;
    if (out_event_type && event_buf_cap > 0) out_event_type[0] = '\0';
    if (!raw_json) return -1;

    int64_t op = -1;
    if (!extract_top_int(raw_json, "op", op)) {
        return -1;
    }

    int64_t seq = -1;
    if (extract_top_int(raw_json, "s", seq) && out_seq) {
        *out_seq = seq;
    }

    std::string event_name;
    if (extract_top_string(raw_json, "t", event_name)) {
        write_cstr(event_name, out_event_type, event_buf_cap);
    }

    return static_cast<int>(op);
}

// Extracts `d.heartbeat_interval` from a HELLO frame (defaults to 41250 if absent).
MF_EXPORT int64_t mf_parse_hello_interval(const char* raw_json) {
    const char* d = find_top_level_key(raw_json, "d");
    if (!d || *d != '{') return 41250;
    int64_t interval_ms = 41250;
    if (extract_top_int(d, "heartbeat_interval", interval_ms) && interval_ms > 0) {
        return interval_ms;
    }
    return 41250;
}

// Returns 1 if INVALID_SESSION `"d"` is `true`, else 0.
MF_EXPORT int mf_parse_invalid_session_resumable(const char* raw_json) {
    const char* d = find_top_level_key(raw_json, "d");
    if (!d) return 0;
    return (std::strncmp(d, "true", 4) == 0) ? 1 : 0;
}

// Extracts `d.session_id` and `d.resume_gateway_url` from a READY dispatch frame.
// Returns 1 if `d` is an object, else 0.
MF_EXPORT int mf_parse_ready_session(
    const char* raw_json,
    char* out_session_id,
    int session_cap,
    char* out_resume_url,
    int resume_cap
) {
    if (out_session_id && session_cap > 0) out_session_id[0] = '\0';
    if (out_resume_url && resume_cap > 0) out_resume_url[0] = '\0';

    const char* d = find_top_level_key(raw_json, "d");
    if (!d || *d != '{') return 0;

    std::string val;
    if (extract_top_string(d, "session_id", val)) {
        write_cstr(val, out_session_id, session_cap);
    }
    if (extract_top_string(d, "resume_gateway_url", val)) {
        write_cstr(val, out_resume_url, resume_cap);
    }
    return 1;
}

// Extracts the raw JSON substring for `"d"` when it is a JSON object `{...}`.
// Returns byte length (>= 2) on success, 0 if `"d"` is null/non-object, -1 if buffer too small.
MF_EXPORT int mf_extract_dispatch_data_json(
    const char* raw_json,
    char* out_buf,
    int out_cap
) {
    if (out_buf && out_cap > 0) out_buf[0] = '\0';
    const char* d = find_top_level_key(raw_json, "d");
    if (!d || *d != '{') return 0;

    const char* end = skip_json_value(d);
    if (!end || end <= d) return 0;

    std::size_t len = static_cast<std::size_t>(end - d);
    if (!out_buf || len >= static_cast<std::size_t>(out_cap)) {
        return -1;
    }
    std::memcpy(out_buf, d, len);
    out_buf[len] = '\0';
    return static_cast<int>(len);
}

// Builds `{"op":1,"d":<seq|null>}`.
MF_EXPORT int mf_build_heartbeat_payload(
    int64_t seq,
    int has_seq,
    char* out_buf,
    int out_cap
) {
    std::string payload = "{\"op\":1,\"d\":";
    if (has_seq) {
        payload += std::to_string(seq);
    } else {
        payload += "null";
    }
    payload.push_back('}');
    return write_checked_cstr(payload, out_buf, out_cap);
}

// Builds `{"op":2,"d":{"token":...,"intents":...,"properties":{...}}}`.
MF_EXPORT int mf_build_identify_payload(
    const char* token,
    int64_t intents,
    const char* os_name,
    const char* browser,
    const char* device,
    char* out_buf,
    int out_cap
) {
    std::string payload = "{\"op\":2,\"d\":{\"token\":\"";
    append_escaped_json(payload, token ? token : "");
    payload += "\",\"intents\":";
    payload += std::to_string(intents);
    payload += ",\"properties\":{\"os\":\"";
    append_escaped_json(payload, os_name ? os_name : "windows");
    payload += "\",\"browser\":\"";
    append_escaped_json(payload, browser ? browser : "mini_framework");
    payload += "\",\"device\":\"";
    append_escaped_json(payload, device ? device : "mini_framework");
    payload += "\"}}}";
    return write_checked_cstr(payload, out_buf, out_cap);
}

// Builds `{"op":6,"d":{"token":...,"session_id":...,"seq":...}}`.
MF_EXPORT int mf_build_resume_payload(
    const char* token,
    const char* session_id,
    int64_t seq,
    char* out_buf,
    int out_cap
) {
    std::string payload = "{\"op\":6,\"d\":{\"token\":\"";
    append_escaped_json(payload, token ? token : "");
    payload += "\",\"session_id\":\"";
    append_escaped_json(payload, session_id ? session_id : "");
    payload += "\",\"seq\":";
    payload += std::to_string(seq);
    payload += "}}";
    return write_checked_cstr(payload, out_buf, out_cap);
}

// Splits a message string against a command prefix (e.g. "!cf heads 100"):
// Returns 1 if matched and extracts lowercase command name + trimmed raw args, else 0.
MF_EXPORT int mf_split_command(
    const char* content,
    const char* prefix,
    char* out_cmd,
    int cmd_cap,
    char* out_args,
    int args_cap
) {
    if (out_cmd && cmd_cap > 0) out_cmd[0] = '\0';
    if (out_args && args_cap > 0) out_args[0] = '\0';
    if (!content || !prefix) return 0;

    const char* p = content;
    while (*p && std::isspace(static_cast<unsigned char>(*p))) ++p;

    std::size_t prefix_len = std::strlen(prefix);
    if (prefix_len == 0 || std::strncmp(p, prefix, prefix_len) != 0) {
        return 0;
    }

    p += prefix_len;
    while (*p && std::isspace(static_cast<unsigned char>(*p))) ++p;
    if (!*p) return 0;

    std::string cmd;
    while (*p && !std::isspace(static_cast<unsigned char>(*p))) {
        cmd.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(*p))));
        ++p;
    }
    if (cmd.empty()) return 0;

    while (*p && std::isspace(static_cast<unsigned char>(*p))) ++p;

    std::string args(p);
    while (!args.empty() && std::isspace(static_cast<unsigned char>(args.back()))) {
        args.pop_back();
    }

    write_cstr(cmd, out_cmd, cmd_cap);
    write_cstr(args, out_args, args_cap);
    return 1;
}

// Clamps an embed RGB color integer into valid 24-bit [0x000000, 0xFFFFFF] bounds.
MF_EXPORT int mf_clamp_embed_color(int64_t color) {
    if (color < 0) return 0;
    if (color > 0xFFFFFF) return 0xFFFFFF;
    return static_cast<int>(color);
}
