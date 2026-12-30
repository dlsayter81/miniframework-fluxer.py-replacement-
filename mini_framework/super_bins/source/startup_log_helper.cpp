// mini_framework/super_bins/source/mf_console_logger.cpp
#include <iostream>
#include <string>

#ifdef _WIN32
    #define EXPORT __declspec(dllexport)
#else
    #define EXPORT __attribute__((visibility("default")))
#endif

namespace ansi {
constexpr const char* RESET   = "\033[0m";
constexpr const char* BOLD    = "\033[1m";
constexpr const char* CYAN    = "\033[36m";
constexpr const char* GREEN   = "\033[32m";
constexpr const char* YELLOW  = "\033[33m";
constexpr const char* MAGENTA = "\033[35m";
constexpr const char* DIM     = "\033[90m";
} // namespace ansi

extern "C" {

EXPORT void log_super_bin(const char* path) {
    if (!path) return;
    std::cout << ansi::BOLD << ansi::MAGENTA << "[SUPER] " << ansi::RESET
              << ansi::DIM << "Loaded: " << ansi::RESET
              << ansi::MAGENTA << path << ansi::RESET << "\n" << std::flush;
}

EXPORT void log_dll(const char* path) {
    if (!path) return;
    std::cout << ansi::BOLD << ansi::CYAN << "[DLL]   " << ansi::RESET
              << ansi::DIM << "Loaded: " << ansi::RESET
              << ansi::CYAN << path << ansi::RESET << "\n" << std::flush;
}

EXPORT void log_cog(const char* name) {
    if (!name) return;
    std::cout << ansi::BOLD << ansi::GREEN << "[COG]   " << ansi::RESET
              << ansi::GREEN << name << ansi::RESET << "\n" << std::flush;
}

EXPORT void log_status(const char* tag, const char* msg) {
    if (!tag || !msg) return;
    std::cout << ansi::BOLD << ansi::YELLOW << "[" << tag << "] " << ansi::RESET
              << ansi::YELLOW << msg << ansi::RESET << "\n" << std::flush;
}

} // extern "C"