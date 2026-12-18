#pragma once
#include <algorithm>
#include <array>
#include <charconv>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <cstring>
#include <string>
#include <vector>
#include <map>
#include <cstdint>
#include <stdexcept>
#ifdef _WIN32
#include <windows.h>
#endif
namespace fs = std::filesystem;
using std::string;
using std::vector;
using Path = fs::path;
using Byte = unsigned char;
#include "lang.inc"
constexpr int NumLang = int(sizeof(steamLang) / sizeof(*steamLang));
constexpr char AppId[] = "4150720", ExeName[] = "PUKEY_GODDESS_SHOT_TRICK.exe";
constexpr wchar_t RunUri[] = L"steam://run/4150720";
inline string lower(string v) {
    for (char &c : v)
        if (c >= 'A' && c <= 'Z') c += 32;
    return v;
}
inline int language(string v) {
    v = lower(v);
    for (int i = 0; i < NumLang; ++i)
        if (v == steamLang[i]) return i;
    if (v == "korean") return 7;
    if (v == "portuguese") return 2;
    return -1;
}
inline int locale(string name) {
    name = lower(name);
    auto s = name.substr(0, 2);
    if (s == "zh")
        return (name.find("hant") != string::npos || name.find("-tw") != string::npos ||
                name.find("-hk") != string::npos || name.find("-mo") != string::npos)
                   ? 12
                   : 10;
    if (s == "es") return name == "es" || name == "es-es" ? 11 : 8;
    const char *codes[] = {"ru", "en", "pt", "fr", "de", "it", "ja", "ko",
                           "es", "pl", "zh", "es", "zh", "th", "tr"};
    for (int i = 0; i < NumLang; i++)
        if (s == codes[i]) return i;
    return 1;
}
inline int chooseLanguage(int manual, int game, int steam, int system) {
    for (int i : {manual, game, steam, system})
        if (i >= 0 && i < NumLang) return i;
    return 1;
}
inline bool linkAt(const Path &p) {
#ifdef _WIN32
    DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_REPARSE_POINT);
#else
    std::error_code e;
    return fs::is_symlink(fs::symlink_status(p, e));
#endif
}
inline bool existsAt(const Path &p) {
    std::error_code e;
    return fs::exists(p, e) || linkAt(p);
}
inline bool dir(const Path &p) {
    std::error_code e;
    return !linkAt(p) && fs::is_directory(p, e);
}
inline bool file(const Path &p) {
    std::error_code e;
    return !linkAt(p) && fs::is_regular_file(p, e);
}
inline bool local(const Path &p) {
    if (!p.is_absolute() || p != p.lexically_normal()) return false;
#ifdef _WIN32
    auto n = p.root_name().native();
    if (n.size() != 2 || n[1] != L':') return false;
    DWORD d = GetDriveTypeW(p.root_path().c_str());
    if (d != DRIVE_FIXED && d != DRIVE_REMOVABLE) return false;
#endif
    return true;
}
inline string readSmall(const Path &p) {
    if (!file(p)) return {};
    std::ifstream f(p, std::ios::binary | std::ios::ate);
    auto n = f.tellg();
    if (n <= 0 || n > 4 * 1024 * 1024) return {};
    string buf((size_t)n, '\0');
    f.seekg(0);
    if (!f.read(buf.data(), n) || buf.find('\0') != string::npos) return {};
    return buf;
}
struct KV {
    string value;
    std::map<string, KV> sub;
    const KV &get(const string &k) const {
        static const KV empty{};
        auto i = sub.find(k);
        return i == sub.end() ? empty : i->second;
    }
};
class Vdf {
    const string &s;
    size_t at = 0, count = 0;
    void ws() {
        for (;;) {
            while (at < s.size() && (unsigned char)s[at] <= 32)
                ++at;
            if (s.compare(at, 2, "//") != 0) return;
            while (at < s.size() && s[at] != '\n')
                ++at;
        }
    }
    string token() {
        ws();
        if (at >= s.size()) throw 1;
        if (s[at] == '"') {
            string a;
            ++at;
            while (at < s.size()) {
                char c = s[at++];
                if (c == '"') return a;
                if (c == '\\' && at < s.size() && (s[at] == '\\' || s[at] == '"')) c = s[at++];
                a += c;
            }
            throw 1;
        }
        size_t start = at;
        while (at < s.size() && (unsigned char)s[at] > 32 && s[at] != '{' && s[at] != '}')
            ++at;
        if (start == at) throw 1;
        return s.substr(start, at - start);
    }
    KV block(int depth) {
        if (depth > 24) throw 1;
        KV result;
        for (;;) {
            ws();
            if (at == s.size()) {
                if (depth) throw 1;
                break;
            }
            if (s[at] == '}') {
                if (!depth) throw 1;
                ++at;
                break;
            }
            if (++count > 100000) throw 1;
            string key = lower(token());
            ws();
            KV v;
            if (at < s.size() && s[at] == '{') {
                ++at;
                v = block(depth + 1);
            } else
                v.value = token();
            if (!result.sub.emplace(key, std::move(v)).second) throw 1;
        }
        return result;
    }

  public:
    explicit Vdf(const string &data) : s(data) {}
    KV read() {
        try {
            if (s.compare(0, 3, "\xef\xbb\xbf") == 0) at = 3;
            return block(0);
        } catch (int) {
            return {};
        }
    }
};
struct Game {
    Path root, steam;
    int lang = -1;
    string build, target, flags;
    // Set only by checkRelease() after a full content and container check.
    bool textVariant = false;
    bool classic = false;
    bool found() const { return !root.empty() && !steam.empty(); }
};
inline bool leafName(const string &s) {
    return !s.empty() && s != "." && s != ".." && s.size() < 220 && s.back() != ' ' && s.back() != '.' &&
           s.find_first_of("\\/:*?<>|\"") == string::npos && s.find('\0') == string::npos;
}
inline Game atLibrary(const Path &lib, const Path &steam) {
    if (!local(lib) || !dir(lib)) return {};
    Path apps = lib / "steamapps";
    if (!dir(apps) || !dir(apps / "common")) return {};
    KV doc = Vdf(readSmall(apps / "appmanifest_4150720.acf")).read();
    const KV &app = doc.get("appstate");
    string name = app.get("installdir").value, flags = app.get("stateflags").value;
    if (app.get("appid").value != AppId || !leafName(name) || flags.empty() || flags.find_first_not_of("0123456789")!=string::npos || flags=="0") return {};
    Path root = apps / "common" / fs::u8path(name);
    if (!dir(root) || !file(root / ExeName)) return {};
    int l = language(app.get("userconfig").get("language").value);
    if (l < 0) l = language(app.get("mountedconfig").get("language").value);
    return {root, steam, l, app.get("buildid").value, app.get("targetbuildid").value, flags};
}
inline Game locate(const vector<Path> &roots, const Path &picked = {}) {
    Game miss;
    for (const Path &raw : roots) {
        auto home = raw.lexically_normal();
        if (!local(home) || !dir(home) || !file(home / "steam.exe")) continue;
        if (miss.steam.empty()) miss.steam = home;
        vector<Path> dirs{home};
        for (Path v : {home / "steamapps" / "libraryfolders.vdf", home / "config" / "libraryfolders.vdf"}) {
            KV doc = Vdf(readSmall(v)).read();
            for (auto &[idx, node] : doc.get("libraryfolders").sub) {
                if (idx.empty() || idx.find_first_not_of("0123456789") != string::npos) continue;
                auto p = node.get("path").value;
                if (p.empty()) p = node.value;
                if (p.empty() || dirs.size() >= 128) continue;
                try {
                    auto d = fs::u8path(p).lexically_normal();
                    if (local(d) && std::find(dirs.begin(), dirs.end(), d) == dirs.end()) dirs.push_back(d);
                } catch (...) {
                }
            }
        }
        // A manual selection still has to resolve to a Steam library and the same appmanifest.
        if (!picked.empty()) {
            auto p = picked.lexically_normal();
            for (int i = 0; i < 4 && !p.empty(); ++i, p = p.parent_path())
                if (local(p) && dir(p / "steamapps")) dirs.insert(dirs.begin(), p);
        }
        for (const Path &d : dirs) {
            try {
                Game g = atLibrary(d, home);
                if (!g.found()) continue;
                if (!picked.empty()) {
                    std::error_code e;
                    bool match = false;
                    for (Path p : {d, d / "steamapps", d / "steamapps" / "common", g.root})
                        if (fs::equivalent(p, picked, e) && !e) match = true;
                    if (!match) continue;
                }
                return g;
            } catch (...) {
            }
        }
    }
    return miss;
}
// A transition in a live Steam session is a local precondition, never a receipt of purchase.
// The client alone decides whether to start the game. No game binary is run by this code.
struct Live {
    uint32_t account = 0, client = 0;
    bool reported = false, process = false;
    bool busy() const { return reported || process; }
    bool valid() const { return account && client; }
};
struct Session {
    enum Phase { Idle, Waiting, Started, Ready } phase = Idle;
    uint32_t user = 0, pid = 0;
    int seen = 0, closed = 0;
    void clear() { *this = Session{}; }
    bool begin(const Live &s, bool requestOK) {
        clear();
        if (s.busy() || !requestOK) return false;
        phase = Waiting;
        return true;
    }
    bool same(const Live &s) const { return s.valid() && user == s.account && pid == s.client; }
    void poll(const Live &s) {
        if (phase == Waiting) {
            if (s.valid() && s.reported && s.process) {
                if (!same(s)) {
                    seen = 0;
                    user = s.account;
                    pid = s.client;
                }
                if (++seen >= 2) phase = Started;
            } else
                seen = 0;
        } else if (phase != Idle) {
            if (!same(s)) {
                clear();
                return;
            }
            if (phase == Started) {
                if (s.busy())
                    closed = 0;
                else if (++closed >= 3)
                    phase = Ready;
            } else if (s.busy())
                clear();
        }
    }
    bool mayInstall(const Live &s) const { return phase == Ready && same(s) && !s.busy(); }
};
