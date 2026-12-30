#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifdef _WIN32
#define MF_EXPORT extern "C" __declspec(dllexport)
#else
#define MF_EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {

int write_checked_cstr(const std::string& src, char* out_buf, int out_cap) {
    if (!out_buf || out_cap <= 0) return -1;
    if (src.size() >= static_cast<std::size_t>(out_cap)) {
        out_buf[0] = '\0';
        return -1;
    }
    if (!src.empty()) {
        std::memcpy(out_buf, src.data(), src.size());
    }
    out_buf[src.size()] = '\0';
    return static_cast<int>(src.size());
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

void append_json_kv_str(std::string& out, bool& has_field, const char* key, const char* val) {
    if (!val) return;
    if (has_field) out.push_back(',');
    out.push_back('"');
    out += key;
    out += "\":\"";
    append_escaped_json(out, val);
    out.push_back('"');
    has_field = true;
}

std::vector<std::string> split_path_segments(const char* path) {
    std::vector<std::string> segs;
    if (!path) return segs;
    const char* p = path;
    while (*p) {
        while (*p == '/') ++p;
        if (!*p) break;
        const char* start = p;
        while (*p && *p != '/' && *p != '?') ++p;
        segs.emplace_back(start, static_cast<std::size_t>(p - start));
        if (*p == '?') break;
    }
    return segs;
}

} // namespace

// Normalizes a REST method + path into a Fluxer rate-limit bucket key.
MF_EXPORT int mf_resolve_bucket(
    const char* method,
    const char* path,
    char* out_buf,
    int out_cap
) {
    if (!method || !path) return -1;
    std::string m(method);
    for (char& ch : m) {
        ch = static_cast<char>(std::toupper(static_cast<unsigned char>(ch)));
    }

    std::vector<std::string> segs = split_path_segments(path);
    std::string bucket;

    if (segs.size() >= 6 && segs[0] == "channels" && segs[2] == "messages" && segs[4] == "reactions") {
        bucket = "REACTIONS:/channels/" + segs[1];
    } else if (segs.size() == 4 && segs[0] == "channels" && segs[2] == "messages" && m == "PATCH") {
        bucket = "PATCH:/channels/" + segs[1] + "/messages";
    } else if (segs.size() == 3 && segs[0] == "channels" && segs[2] == "messages" && m == "POST") {
        bucket = "POST:/channels/" + segs[1] + "/messages";
    } else if (segs.size() >= 6 && segs[0] == "guilds" && segs[2] == "members" && segs[4] == "roles") {
        bucket = "ROLES:/guilds/" + segs[1];
    } else if (segs.size() == 4 && segs[0] == "guilds" && segs[2] == "members" && m == "GET") {
        bucket = "GET:/guilds/" + segs[1] + "/members";
    } else if (segs.size() == 2 && segs[0] == "users" && m == "GET") {
        bucket = "GET:/users";
    } else {
        bucket = m + ":" + path;
    }

    return write_checked_cstr(bucket, out_buf, out_cap);
}

// RFC 3986 percent-encoding (matches urllib.parse.quote(s, safe="")).
MF_EXPORT int mf_url_encode(const char* input, char* out_buf, int out_cap) {
    if (!out_buf || out_cap <= 0) return -1;
    if (!input) {
        out_buf[0] = '\0';
        return 0;
    }

    static const char hex[] = "0123456789ABCDEF";
    int pos = 0;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(input);

    while (*p) {
        unsigned char c = *p++;
        bool unreserved =
            (c >= 'A' && c <= 'Z') ||
            (c >= 'a' && c <= 'z') ||
            (c >= '0' && c <= '9') ||
            c == '-' || c == '_' || c == '.' || c == '~';

        if (unreserved) {
            if (pos + 1 >= out_cap) {
                out_buf[0] = '\0';
                return -1;
            }
            out_buf[pos++] = static_cast<char>(c);
        } else {
            if (pos + 3 >= out_cap) {
                out_buf[0] = '\0';
                return -1;
            }
            out_buf[pos++] = '%';
            out_buf[pos++] = hex[(c >> 4) & 0x0F];
            out_buf[pos++] = hex[c & 0x0F];
        }
    }

    out_buf[pos] = '\0';
    return pos;
}

// Extracts retry_after seconds from a 429 JSON body or plain Retry-After header string.
// Clamps result to >= 0.05 seconds.
MF_EXPORT double mf_parse_retry_after(const char* body_or_header, double default_seconds) {
    double fallback = default_seconds > 0.05 ? default_seconds : 0.05;
    if (!body_or_header || !*body_or_header) return fallback;

    const char* p = body_or_header;
    while (*p && std::isspace(static_cast<unsigned char>(*p))) ++p;

    // Plain numeric header (e.g. "1.5" or "2")
    if (std::isdigit(static_cast<unsigned char>(*p)) || *p == '.') {
        char* endptr = nullptr;
        double val = std::strtod(p, &endptr);
        if (endptr != p) {
            return val > 0.05 ? val : 0.05;
        }
    }

    // JSON body containing `"retry_after": <number>`
    const char* key = std::strstr(body_or_header, "\"retry_after\"");
    if (key) {
        const char* q = key + 13;
        while (*q && std::isspace(static_cast<unsigned char>(*q))) ++q;
        if (*q == ':') {
            ++q;
            while (*q && std::isspace(static_cast<unsigned char>(*q))) ++q;
            char* endptr = nullptr;
            double val = std::strtod(q, &endptr);
            if (endptr != q) {
                return val > 0.05 ? val : 0.05;
            }
        }
    }

    return fallback;
}

// Builds `{"recipient_id":"<id>"}`.
MF_EXPORT int mf_build_create_dm_payload(
    const char* recipient_id,
    char* out_buf,
    int out_cap
) {
    std::string payload = "{\"recipient_id\":\"";
    append_escaped_json(payload, recipient_id ? recipient_id : "");
    payload += "\"}";
    return write_checked_cstr(payload, out_buf, out_cap);
}

// Builds `{"name":"...","value":"...","inline":true|false}`.
MF_EXPORT int mf_build_embed_field_json(
    const char* name,
    const char* value,
    int is_inline,
    char* out_buf,
    int out_cap
) {
    std::string out = "{\"name\":\"";
    append_escaped_json(out, name ? name : "");
    out += "\",\"value\":\"";
    append_escaped_json(out, value ? value : "");
    out += "\",\"inline\":";
    out += (is_inline ? "true" : "false");
    out.push_back('}');
    return write_checked_cstr(out, out_buf, out_cap);
}

// Serializes an Embed into a compact JSON object string without Python json.dumps.
// Pass nullptr for omitted optional strings, and has_color=0 when color is None.
MF_EXPORT int mf_build_embed_json(
    const char* title,
    const char* description,
    int64_t color,
    int has_color,
    const char* url,
    const char* timestamp,
    const char* footer_text,
    const char* footer_icon_url,
    const char* thumbnail_url,
    const char* image_url,
    const char* author_name,
    const char* author_url,
    const char* author_icon_url,
    const char* fields_json_array,
    char* out_buf,
    int out_cap
) {
    std::string out = "{";
    bool has_field = false;

    append_json_kv_str(out, has_field, "title", title);
    append_json_kv_str(out, has_field, "description", description);

    if (has_color) {
        if (has_field) out.push_back(',');
        out += "\"color\":";
        out += std::to_string(color);
        has_field = true;
    }

    append_json_kv_str(out, has_field, "url", url);
    append_json_kv_str(out, has_field, "timestamp", timestamp);

    if (fields_json_array && fields_json_array[0] != '\0') {
        if (has_field) out.push_back(',');
        out += "\"fields\":";
        out += fields_json_array;
        has_field = true;
    }

    if (footer_text) {
        if (has_field) out.push_back(',');
        out += "\"footer\":{\"text\":\"";
        append_escaped_json(out, footer_text);
        out.push_back('"');
        if (footer_icon_url && footer_icon_url[0] != '\0') {
            out += ",\"icon_url\":\"";
            append_escaped_json(out, footer_icon_url);
            out.push_back('"');
        }
        out.push_back('}');
        has_field = true;
    }

    if (thumbnail_url) {
        if (has_field) out.push_back(',');
        out += "\"thumbnail\":{\"url\":\"";
        append_escaped_json(out, thumbnail_url);
        out += "\"}";
        has_field = true;
    }

    if (image_url) {
        if (has_field) out.push_back(',');
        out += "\"image\":{\"url\":\"";
        append_escaped_json(out, image_url);
        out += "\"}";
        has_field = true;
    }

    if (author_name) {
        if (has_field) out.push_back(',');
        out += "\"author\":{\"name\":\"";
        append_escaped_json(out, author_name);
        out.push_back('"');
        if (author_url && author_url[0] != '\0') {
            out += ",\"url\":\"";
            append_escaped_json(out, author_url);
            out.push_back('"');
        }
        if (author_icon_url && author_icon_url[0] != '\0') {
            out += ",\"icon_url\":\"";
            append_escaped_json(out, author_icon_url);
            out.push_back('"');
        }
        out.push_back('}');
        has_field = true;
    }

    out.push_back('}');
    return write_checked_cstr(out, out_buf, out_cap);
}
