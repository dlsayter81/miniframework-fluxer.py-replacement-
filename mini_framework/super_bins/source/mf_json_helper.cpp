#include <cstdio>
#include <cstring>

#if defined(_WIN32)
  #define MF_EXPORT extern "C" __declspec(dllexport)
#else
  #define MF_EXPORT extern "C" __attribute__((visibility("default")))
#endif

static int write_escaped_json(const char* src, char* out, int out_cap) {
    if (!out || out_cap <= 0) return -1;
    if (!src) {
        out[0] = '\0';
        return 0;
    }

    int pos = 0;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(src);

    while (*p != '\0') {
        unsigned char c = *p++;
        const char* esc = nullptr;
        char unicode_buf[7];

        switch (c) {
            case '"':  esc = "\\\""; break;
            case '\\': esc = "\\\\"; break;
            case '\b': esc = "\\b";  break;
            case '\f': esc = "\\f";  break;
            case '\n': esc = "\\n";  break;
            case '\r': esc = "\\r";  break;
            case '\t': esc = "\\t";  break;
            default:
                if (c < 0x20) {
                    std::snprintf(unicode_buf, sizeof(unicode_buf), "\\u%04x", static_cast<unsigned int>(c));
                    esc = unicode_buf;
                }
                break;
        }

        if (esc != nullptr) {
            int len = static_cast<int>(std::strlen(esc));
            if (pos + len >= out_cap) {
                out[pos] = '\0';
                return -1;
            }
            std::memcpy(out + pos, esc, static_cast<size_t>(len));
            pos += len;
        } else {
            if (pos + 1 >= out_cap) {
                out[pos] = '\0';
                return -1;
            }
            out[pos++] = static_cast<char>(c);
        }
    }

    out[pos] = '\0';
    return pos;
}

MF_EXPORT int mf_json_escape(const char* input, char* out_buf, int out_cap) {
    return write_escaped_json(input, out_buf, out_cap);
}

MF_EXPORT int mf_build_message_payload(
    const char* content,
    const char* embeds_json_array,
    char* out_buf,
    int out_cap
) {
    if (!out_buf || out_cap < 4) return -1;

    int pos = 0;
    bool has_field = false;
    out_buf[pos++] = '{';

    if (content != nullptr && content[0] != '\0') {
        const char* key = "\"content\":\"";
        int klen = static_cast<int>(std::strlen(key));
        if (pos + klen + 2 >= out_cap) return -1;

        std::memcpy(out_buf + pos, key, static_cast<size_t>(klen));
        pos += klen;

        int written = write_escaped_json(content, out_buf + pos, out_cap - pos - 2);
        if (written < 0) return -1;
        pos += written;

        out_buf[pos++] = '"';
        has_field = true;
    }

    if (embeds_json_array != nullptr && embeds_json_array[0] != '\0') {
        const char* prefix = has_field ? ",\"embeds\":" : "\"embeds\":";
        int plen = static_cast<int>(std::strlen(prefix));
        int elen = static_cast<int>(std::strlen(embeds_json_array));

        if (pos + plen + elen + 2 >= out_cap) return -1;
        std::memcpy(out_buf + pos, prefix, static_cast<size_t>(plen));
        pos += plen;
        std::memcpy(out_buf + pos, embeds_json_array, static_cast<size_t>(elen));
        pos += elen;
        has_field = true;
    }

    if (pos + 2 > out_cap) return -1;
    out_buf[pos++] = '}';
    out_buf[pos] = '\0';
    return pos;
}

MF_EXPORT int mf_encode_reaction_emoji(const char* emoji, char* out_buf, int out_cap) {
    if (!emoji || !out_buf || out_cap <= 0) return -1;

    // Custom emojis ("name:id") pass through without percent-encoding
    if (std::strchr(emoji, ':') != nullptr) {
        int len = static_cast<int>(std::strlen(emoji));
        if (len >= out_cap) return -1;
        std::memcpy(out_buf, emoji, static_cast<size_t>(len + 1));
        return len;
    }

    static const char hex[] = "0123456789ABCDEF";
    int pos = 0;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(emoji);

    while (*p != '\0') {
        unsigned char c = *p++;
        bool unreserved =
            (c >= 'A' && c <= 'Z') ||
            (c >= 'a' && c <= 'z') ||
            (c >= '0' && c <= '9') ||
            c == '-' || c == '_' || c == '.' || c == '~';

        if (unreserved) {
            if (pos + 1 >= out_cap) return -1;
            out_buf[pos++] = static_cast<char>(c);
        } else {
            if (pos + 3 >= out_cap) return -1;
            out_buf[pos++] = '%';
            out_buf[pos++] = hex[(c >> 4) & 0x0F];
            out_buf[pos++] = hex[c & 0x0F];
        }
    }

    out_buf[pos] = '\0';
    return pos;
}