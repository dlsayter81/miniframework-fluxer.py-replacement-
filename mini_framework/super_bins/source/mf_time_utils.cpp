#include <cctype>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifdef _WIN32
#define MF_EXPORT extern "C" __declspec(dllexport)
#else
#define MF_EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {

constexpr int64_t DEFAULT_EPOCH_MS = 1420070400000LL; // 2015-01-01T00:00:00.000Z

// Howard Hinnant's civil-from-days algorithm (days since 1970-01-01).
void civil_from_days(int64_t z, int& year, unsigned& month, unsigned& day) {
    z += 719468;
    const int64_t era = (z >= 0 ? z : z - 146096) / 146097;
    const unsigned doe = static_cast<unsigned>(z - era * 146097);
    const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    const int64_t y = static_cast<int64_t>(yoe) + era * 400;
    const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const unsigned mp = (5 * doy + 2) / 153;
    day = doy - (153 * mp + 2) / 5 + 1;
    month = mp < 10 ? mp + 3 : mp - 9;
    year = static_cast<int>(y + (month <= 2 ? 1 : 0));
}

// Howard Hinnant's days-from-civil algorithm (days since 1970-01-01).
int64_t days_from_civil(int64_t y, unsigned m, unsigned d) {
    y -= (m <= 2) ? 1 : 0;
    const int64_t era = (y >= 0 ? y : y - 399) / 400;
    const unsigned yoe = static_cast<unsigned>(y - era * 400);
    const unsigned doy = (153 * (m > 2 ? m - 3 : m + 9) + 2) / 5 + d - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + static_cast<int64_t>(doe) - 719468;
}

bool parse_fixed_digits(const char* p, int count, int& out_val) {
    int val = 0;
    for (int i = 0; i < count; ++i) {
        unsigned char c = static_cast<unsigned char>(p[i]);
        if (!std::isdigit(c)) return false;
        val = val * 10 + (c - '0');
    }
    out_val = val;
    return true;
}

} // namespace

// Returns current UTC Unix timestamp in milliseconds.
MF_EXPORT int64_t mf_now_unix_ms() {
    auto now = std::chrono::system_clock::now();
    auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch());
    return static_cast<int64_t>(ms.count());
}

// Formats a Unix millisecond timestamp as `YYYY-MM-DDTHH:MM:SS.sssZ`.
// Returns character length written, or -1 on error.
MF_EXPORT int mf_format_iso8601_utc(int64_t unix_ms, char* out_buf, int out_cap) {
    if (!out_buf || out_cap < 25) {
        if (out_buf && out_cap > 0) out_buf[0] = '\0';
        return -1;
    }

    int64_t total_sec = unix_ms / 1000;
    int64_t rem_ms = unix_ms % 1000;
    if (rem_ms < 0) {
        rem_ms += 1000;
        --total_sec;
    }

    int64_t days = total_sec / 86400;
    int64_t sec_of_day = total_sec % 86400;
    if (sec_of_day < 0) {
        sec_of_day += 86400;
        --days;
    }

    int year = 1970;
    unsigned month = 1, day = 1;
    civil_from_days(days, year, month, day);

    unsigned hour = static_cast<unsigned>(sec_of_day / 3600);
    unsigned minute = static_cast<unsigned>((sec_of_day % 3600) / 60);
    unsigned second = static_cast<unsigned>(sec_of_day % 60);

    int written = std::snprintf(
        out_buf,
        static_cast<std::size_t>(out_cap),
        "%04d-%02u-%02uT%02u:%02u:%02u.%03lldZ",
        year,
        month,
        day,
        hour,
        minute,
        second,
        static_cast<long long>(rem_ms)
    );
    if (written < 0 || written >= out_cap) {
        out_buf[0] = '\0';
        return -1;
    }
    return written;
}

// Formats current UTC time as `YYYY-MM-DDTHH:MM:SS.sssZ`.
MF_EXPORT int mf_now_iso8601(char* out_buf, int out_cap) {
    return mf_format_iso8601_utc(mf_now_unix_ms(), out_buf, out_cap);
}

// Parses an ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SS[.fff][Z|+HH:MM|-HH:MM]`)
// into Unix milliseconds. Returns -1 on invalid input.
MF_EXPORT int64_t mf_parse_iso8601_unix_ms(const char* iso_str) {
    if (!iso_str || std::strlen(iso_str) < 19) return -1;

    int year = 0, month = 0, day = 0, hour = 0, minute = 0, second = 0;
    if (!parse_fixed_digits(iso_str + 0, 4, year)) return -1;
    if (iso_str[4] != '-') return -1;
    if (!parse_fixed_digits(iso_str + 5, 2, month)) return -1;
    if (iso_str[7] != '-') return -1;
    if (!parse_fixed_digits(iso_str + 8, 2, day)) return -1;
    if (iso_str[10] != 'T' && iso_str[10] != 't' && iso_str[10] != ' ') return -1;
    if (!parse_fixed_digits(iso_str + 11, 2, hour)) return -1;
    if (iso_str[13] != ':') return -1;
    if (!parse_fixed_digits(iso_str + 14, 2, minute)) return -1;
    if (iso_str[16] != ':') return -1;
    if (!parse_fixed_digits(iso_str + 17, 2, second)) return -1;

    if (month < 1 || month > 12 || day < 1 || day > 31 ||
        hour < 0 || hour > 23 || minute < 0 || minute > 59 || second < 0 || second > 60) {
        return -1;
    }

    const char* p = iso_str + 19;
    int64_t ms = 0;
    if (*p == '.') {
        ++p;
        int factor = 100;
        while (*p && std::isdigit(static_cast<unsigned char>(*p))) {
            if (factor > 0) {
                ms += (*p - '0') * factor;
                factor /= 10;
            }
            ++p;
        }
    }

    int64_t tz_offset_sec = 0;
    if (*p == '+' || *p == '-') {
        int sign = (*p == '+') ? 1 : -1;
        ++p;
        int tz_h = 0, tz_m = 0;
        if (parse_fixed_digits(p, 2, tz_h)) {
            p += 2;
            if (*p == ':') ++p;
            if (parse_fixed_digits(p, 2, tz_m)) {
                tz_offset_sec = static_cast<int64_t>(sign) * (tz_h * 3600 + tz_m * 60);
            }
        }
    }

    int64_t days = days_from_civil(year, static_cast<unsigned>(month), static_cast<unsigned>(day));
    int64_t total_sec = days * 86400LL + hour * 3600LL + minute * 60LL + second - tz_offset_sec;
    return total_sec * 1000LL + ms;
}

// Extracts Unix milliseconds from a 64-bit snowflake ID.
MF_EXPORT int64_t mf_snowflake_to_unix_ms(int64_t snowflake_id, int64_t epoch_ms) {
    if (snowflake_id <= 0) return 0;
    int64_t ep = (epoch_ms > 0) ? epoch_ms : DEFAULT_EPOCH_MS;
    return (snowflake_id >> 22) + ep;
}

// Extracts snowflake creation time and formats it as ISO-8601 UTC.
MF_EXPORT int mf_snowflake_to_iso8601(
    int64_t snowflake_id,
    int64_t epoch_ms,
    char* out_buf,
    int out_cap
) {
    int64_t unix_ms = mf_snowflake_to_unix_ms(snowflake_id, epoch_ms);
    if (unix_ms <= 0) {
        if (out_buf && out_cap > 0) out_buf[0] = '\0';
        return -1;
    }
    return mf_format_iso8601_utc(unix_ms, out_buf, out_cap);
}
