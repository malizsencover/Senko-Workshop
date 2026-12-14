#pragma once


inline constexpr wchar_t FamMarker[] = L"_SenkoFam";
inline constexpr wchar_t FamLog[] = L"Fam_build.log";
inline constexpr const wchar_t *FamFiles[] = {
    L"SenkoFam_99_P.pak", L"SenkoFam_99_P.ucas", L"SenkoFam_99_P.utoc"
};

inline bool ownedFam(const Game &g, const Path &directory) {
    if (!under(g.root, directory)) return false;
    if (!existsAt(directory)) return true;
    if (!dir(directory) || !file(directory / FamMarker)) return false;
    std::ifstream owner(directory / FamMarker);
    std::string text;
    if (!std::getline(owner, text) || text != "Senko Fam") return false;
    for (const auto &entry : fs::directory_iterator(directory)) {
        const auto leaf = entry.path().filename();
        bool known = leaf == FamMarker;
        for (const auto *name : FamFiles) known = known || leaf == name;
        if (!known || !under(g.root, entry.path()) || !file(entry.path())) return false;
    }
    return true;
}

inline bool clearFam(const Game &g, const Path &directory) {
    if (!ownedFam(g, directory)) return false;
    if (!existsAt(directory)) return true;
    for (const auto *name : FamFiles) fs::remove(directory / name);
    fs::remove(directory / FamMarker);
    return fs::remove(directory);
}

inline bool hasFamImages(const Path &input) {
    if (!dir(input)) return false;
    for (const auto &entry : fs::recursive_directory_iterator(input))
        if (entry.is_regular_file() && lower(entry.path().extension().u8string()) == ".png")
            return true;
    return false;
}

inline bool buildFam(const Path &input, const Path &stage) {
    const auto exe = launcherDir() / L"Tools" / L"FamPack.exe";
    std::wstring command(L"\"" + exe.wstring() + L"\" \"" + input.wstring() + L"\" \"" + stage.wstring() + L"\"");
    SECURITY_ATTRIBUTES attributes{sizeof(attributes), nullptr, TRUE};
    const HANDLE log = CreateFileW((launcherDir() / FamLog).c_str(), GENERIC_WRITE,
                                   FILE_SHARE_READ, &attributes, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (log == INVALID_HANDLE_VALUE) return false;
    const HANDLE noInput = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                       &attributes, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdOutput = startup.hStdError = log;
    startup.hStdInput = noInput;
    PROCESS_INFORMATION process{};
    const BOOL started = CreateProcessW(exe.c_str(), command.data(), nullptr, nullptr, TRUE,
                                        CREATE_NO_WINDOW, nullptr, nullptr, &startup, &process);
    CloseHandle(log);
    if (noInput != INVALID_HANDLE_VALUE) CloseHandle(noInput);
    if (!started) return false;
    CloseHandle(process.hThread);
    const DWORD waited = WaitForSingleObject(process.hProcess, INFINITE);
    DWORD exitCode = 1;
    GetExitCodeProcess(process.hProcess, &exitCode);
    CloseHandle(process.hProcess);
    return waited == WAIT_OBJECT_0 && exitCode == 0;
}

inline bool syncFam(const Game &g, bool enable) {
    const auto content = contentDir(g);
    const auto current = content / L"Paks" / L"SenkoFamMod";
    const auto previous = content / L".previous-SenkoFamMod";
    const auto stage = content / L".stage-SenkoFamMod";
    if (!ownedFam(g, current) || !ownedFam(g, previous) || !clearFam(g, stage)) return false;
    if (existsAt(previous) && !existsAt(current)) fs::rename(previous, current);
    if (!clearFam(g, previous)) return false;

    const auto input = launcherDir() / L"Fam";
    if (enable && hasFamImages(input)) {
        fs::create_directory(stage);
        { std::ofstream marker(stage / FamMarker); marker << "Senko Fam\n"; }
        if (!buildFam(input, stage) || live(g).busy()) {
            clearFam(g, stage);
            return false;
        }
    }
    int files = 0;
    for (const auto *name : FamFiles) if (file(stage / name)) ++files;
    if (files != 0 && files != 3) {
        clearFam(g, stage);
        return false;
    }

    if (existsAt(current)) fs::rename(current, previous);
    try {
        if (files == 3) fs::rename(stage, current);
    } catch (...) {
        if (existsAt(previous)) fs::rename(previous, current);
        throw;
    }
    return clearFam(g, stage) && clearFam(g, previous);
}
