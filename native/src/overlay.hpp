#pragma once
#include "overlay-files.inc"
#include "classic.inc"

inline Path launcherDir() {
    std::vector<wchar_t> path(32768);
    DWORD size = GetModuleFileNameW(nullptr, path.data(), DWORD(path.size()));
    if (!size || size >= path.size()) throw std::runtime_error("launcher path");
    return Path(std::wstring(path.data(), size)).parent_path();
}

inline Path contentDir(const Game &g) {
    return g.root / L"PUKEY_GODDESS_SHOT_TRICK" / L"Content";
}

inline constexpr const wchar_t *patchDirectories[] = {
    L"SenkoSceneMod", L"SenkoVoiceMod", L"SenkoMouthMod", L"SenkoTextureMod", L"SenkoNameMod"
};
inline Path groupDir(const Game &g, Patch patch) {
    return contentDir(g) / L"Paks" / patchDirectories[patch];
}

inline bool baseOK(const Game &g) {
    const auto folder = contentDir(g) / L"Paks";
    if (!g.found() || !under(g.root, folder) || !dir(folder)) return false;
    for (const auto &f : stockFiles(g))
        if (!under(g.root,folder/f.name)||!file(folder/f.name)||digest(folder / f.name) != f.hash) return false;
    return true;
}

enum GroupState { Missing, Complete, Partial, Foreign };
inline GroupState groupStatus(const Game &g, Patch patch, const Path &folder) {
    if (!under(g.root, folder)) return Foreign;
    if (!existsAt(folder)) return Missing;
    if (!dir(folder)) return Foreign;
    size_t present = 0, expected = 0;
    bool stale = false;
    for (const auto &f : overlayFiles) {
        if (f.patch != patch) continue;
        ++expected;
        const auto path = folder / f.name;
        if (!existsAt(path)) continue;
        if (!under(g.root, path) || !file(path)) return Foreign;
        const auto sum = digest(path);
        if (sum != payloadFor(g,f).hash) {
            // Switching back from the modern family is also a recognized migration.
            if(patch==NamesPatch && sum==f.hash){stale=true;++present;continue;}
            const bool knownNameBuild = patch == NamesPatch && ((path.filename() == L"SenkoNames_P.ucas" && sum == "0ecb87c4b51c4516c19644c688deb5ff5e77d90581301a7cc2f3d294ba848f0d") ||
                (path.filename() == L"SenkoNames_P.utoc" && sum == "7be5bd1a38463b7c86c06da7b3d6c43d657542deca75e8fd83b26b2925256730") ||
                (path.filename() == L"SenkoNames_P.utoc" && sum == "d35fdaff1f7fedd5428ceebef1f48eb31c4bce9b3eae77bae64cba789a11e0d6") ||
                (path.filename() == L"SenkoNames_P.ucas" && sum == "f18ae681bb91232d8f78f91825fccb2268730b7539e80122ba490ca8a12b0125") ||
                (path.filename() == L"SenkoNames_P.utoc" && sum == "676eb0deb6dac7ff8c7dca46f5e84c4e0771ea41c71c2c95d7c15853698de069") ||
                (path.filename() == L"SenkoNames_P.ucas" && sum == "0ea7787a4aef6163a043f0c24b431408bcfb7cebaf2025561b764a9b6c230d38") ||
                (path.filename() == L"SenkoNames_P.utoc" && sum == "a872c278e5cf0212211493a89409d47703cb598e17045fc55aad52fb4ecba4f1") ||
                (path.filename() == L"SenkoNames_P.ucas" && sum == "fa1f9bbde929d05c289160adada7fa5f0be7c7c5aa929646cc90dc578593ef78") ||
                (path.filename() == L"SenkoNames_P.ucas" && sum == "677148dffe72910b3128955abd50d69420ba96d2ba8bce66cda64bde4778e414") ||
                (path.filename() == L"SenkoNames_P.utoc" && sum == "49c5e74fb17b6af4b4af209363375b6bc78379c76d1a11ea7884afd2da2efe1b"));
            const bool knownScenesBuild = patch == ScenesPatch && path.filename() == L"SenkoScenes_P.pak" && (sum == "42d950a0ff6d3581430dff840823ee3d2a7562e8def1aecb70942f6e43d0699c" || sum == "3afad67e8287dafb8a7d1eb416f3e105102acf52e01449d7f10b9565b917b5fe" || sum == "ca38987ac7933a1dbf48a69dc18c53afbeb724359e5527ed9c226d2c727d0604" || sum == "a1bd71a09263b366264c3ac6a2c02228fce63ce5df9aad3251d677eed44ef2c6");
            if (!knownNameBuild && !knownScenesBuild && (patch != FamPatch || !((path.filename() == L"SenkoFam_2_P.utoc" && sum == "3908d3dbb56ca2d9020ca2d3d50f1587354f3ba951b022c6b3768825236754d0") ||
                (path.filename() == L"SenkoFam_2_P.ucas" && sum == "f5ef7b21eff55ab8b50f19f4faf7e8613e7826766716d643daead787d2a3cd92") ||
                (path.filename() == L"SenkoFam_2_P.ucas" && sum == "0ba48e7cff84f3b08e1ff55c94d56ed3e5095999e4779dab269851a809259a99") ||
                (path.filename() == L"SenkoFam_2_P.utoc" && sum == "3b7bac59660ffc6df198a03135de51ba3bfa09163978807871c9eff5fda393f0") ||
                (path.filename() == L"SenkoFam_2_P.ucas" && sum == "d8c149234cd11e884adada71cfe03a44d7b40eecc14ed1f2343bb77d48836945") ||
                (path.filename() == L"SenkoFam_2_P.utoc" && sum == "3a7af55e82715c39c6e4ab7f2b267c92b298c682440161cf465dc5b4a70e2d4b") ||
                (path.filename() == L"SenkoFam_2_P.ucas" && sum == "568355dd49b2702cd8f4381d0fcd534810ba7850a3c8fad04e1abce831368381") ||
                (path.filename() == L"SenkoFam_2_P.utoc" && sum == "fe261ef9292ca298847814772b2b2aaf25a84cc83333438321121e178c601764") ||
                (path.filename() == L"SenkoFam_2_P.pak" && sum == "75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd") ||
                (path.filename() == L"SenkoFam_2_P.ucas" && sum == "6ae1eb2a8cfbb0a7706f1d5f833836a441f9df8438839299275c20ebe855cf32") ||
                (path.filename() == L"SenkoFam_2_P.utoc" && sum == "1a88df4bf864876c37acd9244dc903f3951bc6e57b174910957bc641a8199d7d")))) return Foreign;
            stale = true;
        }
        ++present;
    }
    // An early 1.3.1 build embedded the exact same name files in the texture folder.
    // Treat only those signed-off hashes as a migration, preserving unknown files.
    if (patch == FamPatch) {
        for (const auto &f : overlayFiles) {
            if (f.patch != NamesPatch) continue;
            auto legacyPath = folder / f.name;
            if (!existsAt(legacyPath)) continue;
            if (!under(g.root, legacyPath) || !file(legacyPath)) return Foreign;
            const auto legacySum = digest(legacyPath);
            if (legacySum != f.hash && !((legacyPath.filename() == L"SenkoNames_P.pak" && legacySum == "75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd") ||
                (legacyPath.filename() == L"SenkoNames_P.ucas" && legacySum == "ff4d10e933738fe19a7a9c0fc3f173b7fe833abf55085fee3a3e04982c16a3a1") ||
                (legacyPath.filename() == L"SenkoNames_P.utoc" && legacySum == "1bd6bddfccde4f12a74bc001d0a7e4e3b2aae5b34c6a0d40f190aec9b15211d5")))
                return Foreign;
            ++present;
            stale = true;
        }
    }
    if (size_t(std::distance(fs::directory_iterator(folder), fs::directory_iterator())) != present)
        return Foreign;
    return present == expected && !stale ? Complete : Partial;
}

struct Installation {
    std::array<GroupState, PatchCount> groups{};
    PackState state = Incompatible;
    explicit Installation(const Game &g) {
        if (!g.found()) return;
        for (auto patch : {ScenesPatch, VoicePatch, MouthPatch, FamPatch, NamesPatch}) {
            groups[patch] = groupStatus(g, patch, groupDir(g, patch));
            if (groups[patch] == Foreign) return;
        }
        if (groups[ScenesPatch] != Missing) state = On;
        else if (groups[VoicePatch] != Missing || groups[MouthPatch] != Missing ||
                 groups[FamPatch] != Missing || groups[NamesPatch] != Missing || existsAt(contentDir(g) / L"Paks" / L"SenkoFamMod"))
            state = Recover;
        else
            state = (g.textVariant || baseOK(g)) ? Off : Incompatible;
    }
};

inline void unpackFile(const PatchFile &f, const Path &target) {
    HRSRC info = FindResourceW(nullptr, MAKEINTRESOURCEW(f.resource), RT_RCDATA);
    if (!info) throw std::runtime_error("payload");
    auto data = static_cast<const char *>(LockResource(LoadResource(nullptr, info)));
    size_t size = SizeofResource(nullptr, info);
    if (!data || !size) throw std::runtime_error("resource");
    vector<char> decoded;
    if (f.unpacked) {
        decoded.resize(f.unpacked);
        if (stbi_zlib_decode_buffer(decoded.data(), int(decoded.size()), data, int(size)) != int(decoded.size()))
            throw std::runtime_error("unpack");
        data = decoded.data();
        size = decoded.size();
    }
    std::ofstream out(target, std::ios::binary);
    out.write(data, std::streamsize(size));
    out.close();
    if (!out || digest(target) != f.hash) throw std::runtime_error("payload checksum");
}

// Keep every staging directory outside Paks. On failure, put the old directories back in reverse order.
struct PatchTransaction {
    struct Change {
        Patch patch;
        Path live, old, staged;
        bool moved = false, installed = false, prepared = false;
    };
    const Game &game;
    vector<Change> changes;
    bool committed = false;
    explicit PatchTransaction(const Game &g) : game(g) {}

    static void discard(const Change &c, const Path &dir) {
        std::error_code ec;
        if (!existsAt(dir) || linkAt(dir)) return;
        for (const auto &f : overlayFiles)
            if (f.patch == c.patch || (c.patch == FamPatch && f.patch == NamesPatch))
                fs::remove(dir / f.name, ec);
        fs::remove(dir, ec);
    }

    void prepare(Patch patch, GroupState state, bool enable) {
        if (state == Foreign) throw std::runtime_error("foreign patch");
        if (state == (enable ? Complete : Missing)) return;
        const auto name = std::wstring(patchDirectories[patch]);
        Change c{patch, groupDir(game, patch), contentDir(game) / (L".old-" + name),
                 contentDir(game) / (L".next-" + name)};
        if (!under(game.root, c.old) || !under(game.root, c.staged) || existsAt(c.old) || existsAt(c.staged))
            throw std::runtime_error("staging conflict");
        changes.push_back(c);
        if (!enable) return;
        if (!fs::create_directory(c.staged)) {
            changes.pop_back();
            throw std::runtime_error("staging conflict");
        }
        changes.back().prepared = true;
        for (const auto &file : overlayFiles)
            if (file.patch == patch) unpackFile(payloadFor(game,file), c.staged / file.name);
    }

    void publish() {
        for (auto &change : changes) {
            if (existsAt(change.live)) {
                if (groupStatus(game, change.patch, change.live) == Foreign)
                    throw std::runtime_error("patch changed");
                fs::rename(change.live, change.old);
                change.moved = true;
            }
            if (change.prepared) {
                fs::rename(change.staged, change.live);
                change.installed = true;
            }
        }
    }

    ~PatchTransaction() {
        for (auto it = changes.rbegin(); it != changes.rend(); ++it) {
            std::error_code ec;
            if (committed) {
                if (it->moved) discard(*it, it->old);
            } else {
                if (it->installed) fs::rename(it->live, it->staged, ec);
                if (it->moved) fs::rename(it->old, it->live, ec);
                if (it->prepared) discard(*it, it->staged);
            }
        }
    }
};
