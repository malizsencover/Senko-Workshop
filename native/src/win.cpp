#ifndef UNICODE
#define UNICODE
#endif
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include "ui.hpp"
#include "studio.hpp"
#include "overlay.hpp"
#include <windowsx.h>
#include <shlobj.h>
#include <shellapi.h>
#include <tlhelp32.h>
#include <future>
#include <chrono>
using std::wstring;
namespace {
constexpr auto Valve = L"Software\\Valve\\Steam";
constexpr auto AppKey = L"Software\\Valve\\Steam\\Apps\\4150720";
constexpr auto Active = L"Software\\Valve\\Steam\\ActiveProcess";
constexpr auto Preferences = L"Software\\SenkoLauncher";
constexpr auto Store = L"https://store.steampowered.com/app/4150720/";
Block resource(int id) {
    HRSRC h = FindResourceW(nullptr, MAKEINTRESOURCEW(id), RT_RCDATA);
    if (!h) return {nullptr, 0};
    return {(const Byte *)LockResource(LoadResource(nullptr, h)), SizeofResource(nullptr, h)};
}
wstring reg(HKEY hive, LPCWSTR key, LPCWSTR name, DWORD flags = 0) {
    vector<wchar_t> b(32768);
    DWORD n = DWORD(b.size() * sizeof(wchar_t));
    if (RegGetValueW(hive, key, name, RRF_RT_REG_SZ | flags, nullptr, b.data(), &n) != ERROR_SUCCESS) return {};
    return b.data();
}
DWORD number(LPCWSTR key, LPCWSTR name) {
    DWORD v = 0, n = sizeof(v);
    if (RegGetValueW(HKEY_CURRENT_USER, key, name, RRF_RT_REG_DWORD, nullptr, &v, &n) != 0) return 0;
    return v;
}
void save(LPCWSTR key, const wstring &data) {
    RegSetKeyValueW(HKEY_CURRENT_USER, Preferences, key, REG_SZ, data.c_str(),
                    DWORD((data.size() + 1) * sizeof(wchar_t)));
}
vector<Path> homes() {
    vector<Path> out;
    auto add = [&](Path d) {
        if (!d.empty()) {
            d.make_preferred();
            if (std::find(out.begin(), out.end(), d) == out.end()) out.push_back(d);
        }
    };
    add(reg(HKEY_CURRENT_USER, Valve, L"SteamPath"));
    add(Path(reg(HKEY_CURRENT_USER, Valve, L"SteamExe")).parent_path());
    for (DWORD view : {RRF_SUBKEY_WOW6432KEY, RRF_SUBKEY_WOW6464KEY})
        add(reg(HKEY_LOCAL_MACHINE, Valve, L"InstallPath", view));
    wchar_t d[MAX_PATH] = {};
    for (int id : {CSIDL_PROGRAM_FILESX86, CSIDL_PROGRAM_FILES})
        if (SHGetFolderPathW(nullptr, id, nullptr, SHGFP_TYPE_CURRENT, d) == S_OK) add(Path(d) / "Steam");
    return out;
}
bool equalPath(const Path &a, const Path &b) {
    return CompareStringOrdinal(a.c_str(), -1, b.c_str(), -1, TRUE) == CSTR_EQUAL;
}
Path imagePath(DWORD pid) {
    if (!pid) return {};
    HANDLE p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!p) return {};
    vector<wchar_t> s(32768);
    DWORD n = DWORD(s.size());
    BOOL ok = QueryFullProcessImageNameW(p, 0, s.data(), &n);
    CloseHandle(p);
    return ok ? Path(wstring(s.data(), n)) : Path{};
}
Live live(const Game &g) {
    Live s;
    s.reported = number(AppKey, L"Running") != 0;
    auto id = number(Active, L"pid");
    if (id && equalPath(imagePath(id), g.steam / "steam.exe")) {
        s.client = id;
        s.account = number(Active, L"ActiveUser");
    }
    auto snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot == INVALID_HANDLE_VALUE) {
        s.reported = true;
        s.client = 0;
        return s;
    }
    PROCESSENTRY32W item{};
    item.dwSize = sizeof(item);
    auto shipping = g.root / L"PUKEY_GODDESS_SHOT_TRICK" / L"Binaries" / L"Win64" /
                    L"PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe";
    if (!Process32FirstW(snapshot, &item)) {
        CloseHandle(snapshot);
        s.reported = true;
        s.client = 0;
        return s;
    }
    do {
        if (lstrcmpiW(item.szExeFile, L"PUKEY_GODDESS_SHOT_TRICK.exe") &&
            lstrcmpiW(item.szExeFile, L"PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"))
            continue;
        auto name = imagePath(item.th32ProcessID);
        if (name.empty()) {
            s.reported = true;
            s.client = 0;
            continue;
        }
        if (equalPath(name, g.root / ExeName) || equalPath(name, shipping)) s.process = true;
    } while (Process32NextW(snapshot, &item));
    CloseHandle(snapshot);
    return s;
}
int systemLang() {
    wchar_t d[LOCALE_NAME_MAX_LENGTH] = {};
    GetUserDefaultLocaleName(d, LOCALE_NAME_MAX_LENGTH);
    return locale(Path(d).u8string());
}
int steamLanguage() { return language(Path(reg(HKEY_CURRENT_USER, Valve, L"Language")).u8string()); }
Path selectFolder(HWND owner) {
    IFileOpenDialog *f = nullptr;
    Path out;
    if (SUCCEEDED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&f)))) {
        FILEOPENDIALOGOPTIONS opts = 0;
        f->GetOptions(&opts);
        f->SetOptions(opts | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_DONTADDTORECENT);
        if (f->Show(owner) == S_OK) {
            IShellItem *it = nullptr;
            if (SUCCEEDED(f->GetResult(&it))) {
                PWSTR d = nullptr;
                if (SUCCEEDED(it->GetDisplayName(SIGDN_FILESYSPATH, &d))) {
                    out = d;
                    CoTaskMemFree(d);
                }
                it->Release();
            }
        }
        f->Release();
    }
    return out;
}
#include "fam.hpp"
#include "compat.hpp"
#include "writer.hpp"

enum Task { Scan, Manual, Check, Apply, Restore, ToggleVoice, ToggleTextures };
struct Result {
    Task task;
    Game g;
    PackState state = Incompatible;
    bool success = false;
    bool busy = false;
    bool famError = false;
    Notice notice = Verified;
    bool original=false;
    bool customMismatch=false;
    bool inspected=false;
    bool wantsSteam() const {
        // The verified custom layer is independently playable, including when
        // the bundled layers have never been installed.
        return task==Check && success && !busy && !customMismatch &&
            notice!=Updating && notice!=Conflict && (original || (state==On && notice!=StockOnly));
    }
    bool texturesActive = false;
    bool scenesActive = false;
    void status(const Installation &installed) {
        inspected = true;
        state = installed.state;
        scenesActive = installed.groups[ScenesPatch] == Complete;
        texturesActive = installed.groups[FamPatch] == Complete;
    }
};

Result work(Task t, Game previous, Path pick, Session proof, bool voice, bool textures) {
    Result r{t, {}};
    try {
        PackageWriter writer;
        const auto roots = homes();
        if (t == Scan || t == Manual) {
            r.g = locate(roots, pick);
            if (!r.g.found() && t == Scan && !pick.empty()) r.g = locate(roots);
            if (t == Manual && !r.g.found()) return r;
            if (r.g.found()) {
                if (!writer) {r.notice=Conflict;r.success=true;return r;}
                r.notice=checkRelease(r.g);
                if(r.notice!=Updating) {
                    Installation onDisk(r.g);
                    r.status(onDisk);
                    if(!recognized(onDisk))r.notice=Conflict;
                }
            }
            r.success = true;
            return r;
        }
        r.g = locate(roots, previous.root);
        if (!r.g.found() || !equalPath(r.g.root, previous.root) || !equalPath(r.g.steam, previous.steam))
            return r;
        const auto now=live(r.g);
        r.busy=now.busy();
        if(r.busy){r.success=t==Check;return r;}
        r.notice=checkRelease(r.g);
        auto stay=[&](){return stableManifest(r.g) && !live(r.g).busy();};
        auto stop=[&](Notice reason){r.notice=reason;r.success=true;return r;};
        if(!writer)return stop(Conflict);
        if(r.notice==Updating || r.notice==Conflict)return stop(r.notice);
        if(!stay())return stop(Updating);
        // The independent workshop layer must never appear in a vanilla launch.
        const auto custom=contentDir(r.g)/L"Paks"/L"SenkoCustom";
        if(existsAt(contentDir(r.g)/L".senko-open-write"))return stop(Conflict);
        if(existsAt(contentDir(r.g)/L"Paks"/L"SenkoReel137"))return stop(Conflict);
        bool customName=false;
        if(existsAt(custom) && (t==Restore || !workshopMatches(r.g,&customName))){
            r.customMismatch=t==Check;
            return stop(Conflict);
        }
        if(r.notice==StockOnly){
            if(t!=Check)return stop(StockOnly);
            if(!moveManaged(r.g,true,stay))return stop(stay()?Conflict:Updating);
            r.state=Off;
            r.inspected=true;
            r.original=true;
            r.success=true;
            return r;
        }
        if(hasParked(r.g) && !moveManaged(r.g,false,stay))return stop(stay()?Conflict:Updating);
        const Installation before(r.g);
        r.status(before);
        if (!recognized(before)) return stop(Conflict);
        // A Workshop-only setup may be tested before installing the Senko bundle.
        if (t == Check && r.state == Off && existsAt(custom)) {
            if (!file(custom / L"workshop.json") || !file(custom / L"SenkoCustom_3_P.utoc") ||
                !file(custom / L"SenkoCustom_3_P.pak") || !file(custom / L"SenkoCustom_3_P.ucas")) return stop(Conflict);
            r.original = true;
            r.success = true;
            return r;
        }
        if (t == Check && (r.busy || r.state != On)) {
            r.success = true;
            return r;
        }
        if (r.busy || r.state == Incompatible) return r;
        const bool toggle = t == ToggleVoice || t == ToggleTextures;
        if (toggle && r.state == Off) {
            r.success = true;  // Save the preference for first install.
            return r;
        }
        const bool restore = t == Restore;
        const bool first = t == Apply && r.state == Off && proof.mayInstall(now);
        if (!first && r.state != On && !(restore && r.state == Recover)) return r;
        if(!stableManifest(r.g))return stop(Updating);

        PatchTransaction transaction(r.g);
        if (!toggle) transaction.prepare(ScenesPatch, before.groups[ScenesPatch], !restore);
        // Never leave the old, crash-prone script package mounted even when only voice was toggled.
        const bool useNames=!restore && !r.g.textVariant && !customName;
        transaction.prepare(NamesPatch, before.groups[NamesPatch], useNames);
        if (t != ToggleTextures) transaction.prepare(VoicePatch, before.groups[VoicePatch], !restore && voice);
        if (t != ToggleVoice) {
            transaction.prepare(MouthPatch, before.groups[MouthPatch], false);
            transaction.prepare(FamPatch, before.groups[FamPatch], !restore && textures);
        }
        const auto current = live(r.g);
        if (current.busy() || (first && !proof.mayInstall(current))) {
            r.busy = current.busy();
            return r;
        }
        if(!stableManifest(r.g))return stop(Updating);
        transaction.publish();
        // Verify the final paths while the rollback copies still exist.
        const Installation after(r.g);
        if (after.state == Incompatible && !restore) return r;
        if (!toggle && after.groups[ScenesPatch] != (restore ? Missing : Complete)) return r;
        if (after.groups[NamesPatch] != (useNames ? Complete : Missing)) return r;
        if (t != ToggleTextures && after.groups[VoicePatch] != (!restore && voice ? Complete : Missing))
            return r;
        if (t != ToggleVoice && (after.groups[MouthPatch] != Missing ||
            after.groups[FamPatch] != (!restore && textures ? Complete : Missing))) return r;
        if (t != ToggleVoice && !syncFam(r.g, !restore && textures)) {
            r.famError = true;
            return r;
        }
        if(!stableManifest(r.g))return stop(Updating);
        transaction.committed = true;
        r.status(after);
        if (restore && r.state == Recover) r.state = (r.g.textVariant || baseOK(r.g)) ? Off : Incompatible;
        r.success = true;
    } catch (...) {
        r.success = false;
    }
    return r;
}
constexpr wchar_t ClassName[] = L"SenkoLauncher.4150720.1";
struct App {
    HWND window = nullptr;
    Renderer renderer;
    std::unique_ptr<Studio> studio;
    std::chrono::steady_clock::time_point introStart{};
    float introPainted = 0;
    bool introFrameReady = false;

    void endIntro() noexcept {
        if (!studio) return;
        KillTimer(window,3);
        studio.reset();
        InvalidateRect(window,nullptr,FALSE);
    }
    void startIntro() noexcept {
        BOOL animated=TRUE;
        HIGHCONTRASTW hc{sizeof(hc)};
        if ((SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION,0,&animated,0) && !animated) ||
            (SystemParametersInfoW(SPI_GETHIGHCONTRAST,sizeof(hc),&hc,0) && (hc.dwFlags&HCF_HIGHCONTRASTON)))
            return;
        try {
            studio=std::make_unique<Studio>(resource(103));
            introPainted=0;
            introFrameReady=false;
            studio->draw(0,renderer.displayPixels);
            introStart=std::chrono::steady_clock::now();
            if(!SetTimer(window,3,15,nullptr))endIntro();
        } catch (...) { endIntro(); } // Decorative resources may never block the launcher.
    }
    void animateIntro() noexcept {
        if(!studio)return;
        float elapsed=std::chrono::duration<float>(std::chrono::steady_clock::now()-introStart).count();
        if(elapsed>=Studio::duration || IsIconic(window)){endIntro();return;}
        try {
            if (elapsed>=.8f && elapsed<=Studio::revealAt && studio->paintTime>=.8f)return;
            studio->draw(elapsed,renderer.displayPixels);
            introFrameReady=true;
            InvalidateRect(window,nullptr,FALSE);
        } catch (...) {endIntro();}
    }
    bool revealed(int x,int y) const {
        // Accept a control only once the brush has actually uncovered it.
        if(!studio)return true;
        return x < Studio::edgeAt(introPainted,y)-55.f;
    }
    ScreenState ui;
    Game game;
    Session session;
    std::future<Result> job;
    ULONGLONG deadline = 0, manifestCheck=0;
    HANDLE editor=nullptr;
    ~App(){if(editor)CloseHandle(editor);}
    bool editorSignal(bool raise){
        HANDLE h=OpenEventW(raise?EVENT_MODIFY_STATE:SYNCHRONIZE,FALSE,
            raise?L"Local\\SenkoWorkshop.4150720.Show.1":L"Local\\SenkoWorkshop.4150720.Ready.1");
        if(!h)return false;
        if(raise){
            if(editor)AllowSetForegroundWindow(GetProcessId(editor));
            SetEvent(h);
        }
        CloseHandle(h);return true;
    }
    void pollEditor(){
        if(!editor)return;
        const bool exited=WaitForSingleObject(editor,0)!=WAIT_TIMEOUT;
        const bool opening=!exited && ui.opening && !editorSignal(false);
        if(exited){CloseHandle(editor);editor=nullptr;}
        if(!ui.opening)return;
        ui.opening=opening?1+ui.opening%10:0;
        if(ui.page==Home)draw();
    }
    App() : renderer(resource(101), resource(102)) {
        ui.textures = reg(HKEY_CURRENT_USER, Preferences, L"UseFamTextures") != L"0";
        ui.voice = reg(HKEY_CURRENT_USER,Preferences,L"UseSenkoVoice")!=L"0";
        ui.manual = language(Path(reg(HKEY_CURRENT_USER, Preferences, L"Language")).u8string());
        lang();
    }
    void lang() { ui.lang = chooseLanguage(ui.manual, game.lang, steamLanguage(), systemLang()); }
    void draw() {
        renderer.render(ui);
        InvalidateRect(window, nullptr, FALSE);
    }
    void page(Page p) {
        ui.page = p;
        ui.hot = ui.focus = ui.down = 0;
        draw();
    }
    void start(Task t, Path p = {}) {
        if (job.valid()) return;
        if (t == Scan || t == Manual) session.clear();
        page(Busy);
        job = std::async(std::launch::async, work, t, game, p, session,
                         t == ToggleVoice ? !ui.voice : ui.voice,
                         t == ToggleTextures ? !ui.textures : ui.textures);
    }
    bool shell(LPCWSTR target) {
        return (INT_PTR)ShellExecuteW(window, L"open", target, nullptr, nullptr, SW_SHOWNORMAL) > 32;
    }
    void run(bool testing) {
        PackageWriter writer;
        if (!writer) {ui.notice=Conflict;page(Home);return;}
        auto current = locate(homes(), game.root);
        if (!game.found() || !current.found() || !equalPath(current.root, game.root) ||
            !equalPath(current.steam, game.steam)) {
            page(Error);
            return;
        }
        if(!sameRelease(game,current)){
            ui.notice=Updating;page(Home);return;
        }
        if(existsAt(contentDir(current)/L".senko-open-write")){ui.notice=Conflict;page(Home);return;}
        Live s = live(current);
        if (s.busy()) {
            page(Playing);
            return;
        }
        // Only Steam can start the application. A successful URI dispatch is not proof of a license.
        if (!shell(RunUri)) {
            page(Error);
            return;
        }
        if (testing) {
            session.begin(s, true);
            deadline = GetTickCount64() + 180000;
            page(Waiting);
        } else {
            session.clear();
            page(Home);
            ShowWindow(window, SW_MINIMIZE);
        }
    }
    void tick() {
        using namespace std::chrono;
        pollEditor();
        if (job.valid() && job.wait_for(milliseconds(0)) == std::future_status::ready) {
            auto r = job.get();
            // A running game can short-circuit work() before any files were inspected.
            // Its default Result is not an installation snapshot.
            if (r.busy) {
                session.clear();
                page(Playing);
                return;
            }
            if (r.g.found() || (r.task == Scan && r.success)) {
                const bool changed=!game.found() || !r.g.found() || !equalPath(game.root,r.g.root);
                game = r.g;
                ui.hasSteam = !game.steam.empty();
                ui.installed = game.found();
                ui.notice=r.notice;
                if (r.inspected || changed) {
                    ui.state = r.state;
                    ui.scenesActive = r.scenesActive;
                    ui.texturesActive = r.texturesActive;
                }
                lang();
            }
            if (!r.success) {
                session.clear();
                page(Error);
                if (r.famError) {
                    const auto path = launcherDir() / FamLog;
                    const wchar_t *hint = ui.lang == 0
                        ? L"Ошибка сборки текстур Сенко. Подробности в журнале"
                        : L"Could not build the Senko patch. Build log";
                    MessageBoxW(window, (std::wstring(hint) + L"\n" + path.wstring()).c_str(),
                                L"Senko (PNG)", MB_OK | MB_ICONERROR);
                }
                return;
            }
            if (r.task == Manual) save(L"Library", game.root.wstring());
            if (r.task == Scan || r.task == Manual) {
                page(Home);
                return;
            }
            if (r.wantsSteam()) {
                run(false);
                return;
            }
            if (r.notice==Updating || r.notice==Conflict || r.notice==StockOnly) {
                session.clear();
                page(Home);
                if(r.customMismatch)
                    MessageBoxW(window,ui.lang==0 ?
                        L"Открой «Свои ассеты» и проверь замены после обновления игры." :
                        L"Open Custom assets to review your replacements after the game update.",
                        L"Senko Workshop",MB_OK|MB_ICONINFORMATION);
                return;
            }
            if (r.task == ToggleVoice || r.task == ToggleTextures) {
                const bool audio = r.task == ToggleVoice;
                bool &value = audio ? ui.voice : ui.textures;
                value = !value;
                save(audio ? L"UseSenkoVoice" : L"UseFamTextures", value ? L"1" : L"0");
                page(Settings);
                return;
            }
            if (r.task == Restore) {
                session.clear();
                page(Settings);
                return;
            }
            if (r.task == Apply) {
                if (ui.state != On) {
                    page(Error);
                    return;
                }
                run(false);
                return;
            }
            if (r.state == Off)
                page(session.mayInstall(live(game)) ? Confirm : First);
            else
                page(Unsupported);
        }
        if(ui.page==Home && !job.valid() && game.found() && !IsIconic(window) &&
           GetTickCount64()>=manifestCheck){
            manifestCheck=GetTickCount64()+5500;
            auto newer=atLibrary(game.root.parent_path().parent_path().parent_path(),game.steam);
            if(newer.found() && (game.build!=newer.build || game.flags!=newer.flags || game.target!=newer.target)){
                start(Scan,game.root);return;
            }
        }
        if (ui.page == Waiting || ui.page == CloseGame) {
            session.poll(live(game));
            if (session.phase == Session::Ready)
                page(Confirm);
            else if (session.phase == Session::Started && ui.page != CloseGame)
                page(CloseGame);
            else if (session.phase == Session::Idle ||
                     (session.phase == Session::Waiting && GetTickCount64() > deadline)) {
                session.clear();
                page(Error);
            }
        }
    }
    void act(int a) {
        if (!a || ui.page == Busy) return;
        if (a == Quit) {
            DestroyWindow(window);
            return;
        }
        if (a == Minimize) {
            ShowWindow(window, SW_MINIMIZE);
            return;
        }
        if (a == Back) {
            if (ui.page == Waiting || ui.page == CloseGame) session.clear();
            page(Home);
            return;
        }
        if (a == Auto || (a >= Pick && a < Pick + NumLang)) {
            ui.manual = a == Auto ? -1 : a - Pick;
            save(L"Language", ui.manual < 0 ? L"" : Path(steamLang[ui.manual]).wstring());
            lang();
            page(Home);
            return;
        }
        switch (a) {
        case Workshop: {
            pollEditor();
            if(editorSignal(true) || editor)break;
            auto tool=launcherDir()/L"Workshop"/L"SenkoWorkshop.exe";
            if(!file(tool)){page(Error);return;}
            wstring args=L"--lang "+std::to_wstring(ui.lang);
            if(game.found())args+=L" --game \""+game.root.wstring()+L"\"";
            auto folder=tool.parent_path();
            ui.opening=1;draw();UpdateWindow(window);
            SHELLEXECUTEINFOW info{};
            info.cbSize=sizeof(info);info.fMask=SEE_MASK_NOCLOSEPROCESS|SEE_MASK_FLAG_NO_UI;
            info.hwnd=window;info.lpVerb=L"open";info.lpFile=tool.c_str();
            info.lpParameters=args.c_str();info.lpDirectory=folder.c_str();info.nShow=SW_SHOWNORMAL;
            if(!ShellExecuteExW(&info)||!info.hProcess){
                ui.opening=0;page(Error);
            }else editor=info.hProcess;
            break;
        }
        case Play:
            if (game.found()) start(Check);
            break;
        case TextureToggle:
            if (ui.page == Settings) start(ToggleTextures);
            break;
        case VoiceToggle:
            if(ui.page==Settings) start(ToggleVoice);
            break;
        case Options:
            page(Settings);
            break;
        case Guide:
            page(Instructions);
            break;
        case About:
            page(Info);
            break;
        case Lang:
            page(Languages);
            break;
        case Authorize:
            if (ui.page == First) run(true);
            break;
        case Activate:
            if (ui.page == Confirm) start(Apply);
            break;
        case Vanilla:
            if (ui.page == Unsupported && ui.state == Incompatible) start(Check);
            break;
        case NoticeTelegram:
        case Social:
            if (!shell(L"https://t.me/malizsenkover")) page(Error);
            break;
        case Discord:
            if (!shell(L"https://discord.gg/FrSn6JyWqe")) page(Error);
            break;
        case Donate:
            if (!shell(L"https://dalink.to/malizsencover")) page(Error);
            break;
        case SteamStore:
            if (!shell(Store)) page(Error);
            break;
        case Choose: {
            auto p = selectFolder(window);
            if (!p.empty()) start(Manual, p);
            break;
        }
        case OpenFam: {
            const auto input = launcherDir() / L"Fam";
            fs::create_directories(input);
            if (!shell(input.c_str())) page(Error);
            break;
        }
        case OpenFolder:
            if (game.found() && dir(game.root) && !shell(game.root.c_str())) page(Error);
            break;
        case Revert:
            if (ui.page == Undo)
                start(Restore);
            else
                page(Undo);
            break;
        case Rescan:
            save(L"Library", L"");
            start(Scan);
            break;
        }
    }
    int at(LPARAM lp) {
        RECT c{};
        GetClientRect(window, &c);
        return renderer.find(GET_X_LPARAM(lp) * W / std::max(c.right, 1L),
                             GET_Y_LPARAM(lp) * H / std::max(c.bottom, 1L));
    }
    void paint() {
        PAINTSTRUCT ps{};
        HDC dc = BeginPaint(window, &ps);
        RECT c{};
        GetClientRect(window, &c);
        BITMAPINFO bi{};
        auto &h = bi.bmiHeader;
        h.biSize = sizeof(h);
        h.biWidth = W;
        h.biHeight = -H;
        h.biPlanes = 1;
        h.biBitCount = 32;
        h.biCompression = BI_RGB;
        SetStretchBltMode(dc, HALFTONE);
        SetBrushOrgEx(dc, 0, 0, nullptr);
        const auto& pixels=studio?studio->frame:renderer.displayPixels;
        if(studio && introFrameReady)introPainted=studio->paintTime;
        StretchDIBits(dc, 0, 0, c.right, c.bottom, 0, 0, W, H, pixels.data(), &bi, DIB_RGB_COLORS,
                      SRCCOPY);
        EndPaint(window, &ps);
    }
    void tab(bool backwards) {
        auto &h = renderer.hits;
        if (h.empty()) return;
        int n = (int)h.size(), i = backwards ? 0 : -1;
        for (int j = 0; j < n; j++)
            if (h[j].a == ui.focus) i = j;
        ui.focus = h[(i + n + (backwards ? -1 : 1)) % n].a;
        ui.hot = 0;
        draw();
    }
};
App *app = nullptr;
LRESULT CALLBACK proc(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    try {
        auto &a = *app;
        switch (msg) {
        case WM_CREATE:
            a.window = h;
            SetTimer(h, 1, 350, nullptr);
            SetTimer(h, 2, 68, nullptr);
            a.start(Scan, Path(reg(HKEY_CURRENT_USER, Preferences, L"Library")));
            a.startIntro();
            return 0;
        case WM_TIMER:
            if(wp==3){a.animateIntro();return 0;}
            if (wp == 2) {
                if(a.studio)return 0;
                if (a.ui.page == Home && !IsIconic(h) && IsWindowVisible(h) && GetForegroundWindow()==h) {
                    a.renderer.lantern(float(GetTickCount64()%1200000)*.001f);
                    InvalidateRect(h, nullptr, FALSE);
                }
                return 0;
            }
            a.tick();
            return 0;
        case WM_ERASEBKGND:
            return 1;
        case WM_PAINT:
            a.paint();
            return 0;
        case WM_MOUSEMOVE: {
            if(a.studio)return 0;
            TRACKMOUSEEVENT ev{sizeof(ev), TME_LEAVE, h, 0};
            TrackMouseEvent(&ev);
            int i = a.at(lp);
            SetCursor(LoadCursorW(nullptr, i ? IDC_HAND : IDC_ARROW));
            if (i != a.ui.hot) {
                a.ui.hot = i;
                a.ui.focus = 0;
                a.draw();
            }
            return 0;
        }
        case WM_MOUSELEAVE:
            if (a.ui.hot) {
                a.ui.hot = 0;
                a.draw();
            }
            return 0;
        case WM_SETCURSOR:
            if (LOWORD(lp) == HTCLIENT) {
                SetCursor(LoadCursorW(nullptr, a.ui.hot ? IDC_HAND : IDC_ARROW));
                return TRUE;
            }
            break;
        case WM_LBUTTONDOWN: {
            if (a.studio) {
                RECT rc{};GetClientRect(h,&rc);
                bool uncovered=a.revealed(GET_X_LPARAM(lp)*W/std::max(rc.right,1L),
                                          GET_Y_LPARAM(lp)*H/std::max(rc.bottom,1L));
                a.endIntro();
                if(!uncovered)return 0;
            }
            int i = a.at(lp);
            if (i) {
                a.ui.down = i;
                SetCapture(h);
                a.draw();
            } else if (a.ui.page == Home) {
                ReleaseCapture();
                SendMessageW(h, WM_NCLBUTTONDOWN, HTCAPTION, 0);
            }
            return 0;
        }
        case WM_LBUTTONUP: {
            int old = a.ui.down;
            a.ui.down = 0;
            if (GetCapture() == h) ReleaseCapture();
            if (old && old == a.at(lp))
                a.act(old);
            else if (old)
                a.draw();
            return 0;
        }
        case WM_CAPTURECHANGED:
            if (a.ui.down) {
                a.ui.down = 0;
                a.draw();
            }
            return 0;
        case WM_KEYDOWN:
            if(a.studio && (wp==VK_ESCAPE || wp==VK_SPACE || wp==VK_RETURN || wp==VK_TAB ||
                            wp==VK_LEFT || wp==VK_RIGHT || wp==VK_UP || wp==VK_DOWN)) {
                bool playVisible=a.revealed(433,280);
                a.endIntro();
                if(wp==VK_ESCAPE || wp==VK_SPACE || (wp==VK_RETURN && !playVisible))return 0;
            }
            if (wp == VK_TAB || wp == VK_LEFT || wp == VK_RIGHT || wp == VK_UP || wp == VK_DOWN) {
                a.tab(wp == VK_LEFT || wp == VK_UP || (wp == VK_TAB && GetKeyState(VK_SHIFT) < 0));
                return 0;
            }
            if (lp & (1u << 30)) return 0;
            if (wp == VK_ESCAPE) {
                if (a.ui.page != Home) a.act(Back);
                return 0;
            }
            if (wp == VK_RETURN || wp == VK_SPACE) {
                a.act(a.ui.focus ? a.ui.focus : ((a.ui.page == Home && a.ui.installed) ? Play : None));
                return 0;
            }
            if (wp == VK_F5 && a.ui.page == Home) {
                a.act(Rescan);
                return 0;
            }
            break;
        case WM_CLOSE:
            if (!a.job.valid()) DestroyWindow(h);
            return 0;
        case WM_DESTROY:
            a.endIntro();
            KillTimer(h, 1);
            KillTimer(h, 2);
            PostQuitMessage(0);
            return 0;
        }
    } catch (...) {
        if (app && app->window) app->page(Error);
        return 0;
    }
    return DefWindowProcW(h, msg, wp, lp);
}
} // namespace
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, LPWSTR, int) {
    HANDLE guard = CreateMutexW(nullptr, FALSE, L"Local\\SenkoLauncher.4150720.ModManager");
    if (!guard) return 1;
    if (GetLastError() == ERROR_ALREADY_EXISTS) {
        if (auto prev = FindWindowW(ClassName, nullptr)) {
            DWORD owner = 0;
            GetWindowThreadProcessId(prev, &owner);
            if (!equalPath(imagePath(owner), imagePath(GetCurrentProcessId()))) {
                const auto preference = reg(HKEY_CURRENT_USER, Preferences, L"Language");
                const bool ru = preference == L"russian" || (preference.empty() &&
                    PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_RUSSIAN);
                wchar_t previousTitle[200]{};
                GetWindowTextW(prev, previousTitle, 200);
                const wstring msg = wstring(ru
                    ? L"Уже открыта другая копия лаунчера. Закройте её и снова запустите эту версию.\n\n"
                    : L"Another copy of the launcher is running. Close that window and start this version again.\n\n")
                    + previousTitle + L"\n" + imagePath(owner).wstring();
                MessageBoxW(nullptr, msg.c_str(), L"Senko Mod 1.5.1 beta", MB_OK | MB_ICONINFORMATION | MB_SETFOREGROUND);
            } else {
                ShowWindow(prev, SW_RESTORE);
                SetForegroundWindow(prev);
            }
        }
        CloseHandle(guard);
        return 0;
    }
    HRESULT com = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    int code = 0;
    try {
        App a;
        app = &a;
        WNDCLASSEXW wc{};
        wc.cbSize = sizeof(wc);
        wc.hInstance = instance;
        wc.lpfnWndProc = proc;
        wc.lpszClassName = ClassName;
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        wc.hIcon = LoadIconW(instance, MAKEINTRESOURCEW(1));
        wc.hIconSm = wc.hIcon;
        if (!RegisterClassExW(&wc)) throw 1;
        RECT desk{};
        SystemParametersInfoW(SPI_GETWORKAREA, 0, &desk, 0);
        int ww = desk.right - desk.left, hh = desk.bottom - desk.top;
        HDC dc = GetDC(nullptr);
        double dpi = GetDeviceCaps(dc, LOGPIXELSX) / 96.;
        ReleaseDC(nullptr, dc);
        double scale = std::max(.25, std::min({dpi, (ww - 16.) / W, (hh - 16.) / H}));
        int width = int(W * scale), height = int(H * scale);
        HWND win =
            CreateWindowExW(WS_EX_APPWINDOW, ClassName, L"Senko Mod 1.5.1 beta  |  @malizsencover",
                            WS_POPUP | WS_MINIMIZEBOX | WS_SYSMENU, desk.left + (ww - width) / 2,
                            desk.top + (hh - height) / 2, width, height, nullptr, nullptr, instance, nullptr);
        if (!win) throw 2;
        ShowWindow(win, SW_SHOW);
        UpdateWindow(win);
        MSG m{};
        while (GetMessageW(&m, nullptr, 0, 0) > 0) {
            TranslateMessage(&m);
            DispatchMessageW(&m);
        }
    } catch (...) {
        MessageBoxW(nullptr, L"SenkoLauncher.exe", L"Senko Mod", MB_OK | MB_ICONERROR);
        code = 1;
    }
    if (SUCCEEDED(com)) CoUninitialize();
    CloseHandle(guard);
    return code;
}
