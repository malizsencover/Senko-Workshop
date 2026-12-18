# Senko · Asset Workshop
Windows · **1.5.1 beta** · PGST on Steam · Builds **27430232** and **27263398**

**[Windows releases](https://github.com/malizsencover/Senko-Workshop/releases)** · [Community mods on Discord](https://discord.gg/FrSn6JyWqe)

**Playing for the first time?** Install Pukey Goddess Shot Trick on Steam and close it. Extract the entire Win64 ZIP to a fresh folder. Keep `Workshop` beside `SenkoLauncher.exe`. Run the launcher and hit **Play** for Senko, or **Custom assets** to try a community mod. GitHub's **Code → Download ZIP** contains the source files only.

Senko Workshop lets players preview, export and replace images, sounds and movies from a local Steam installation. They can share selected changes as a single .senkomod preset and undo the last import. This repository contains the editor, the Windows launcher source, build instructions and tests. Game content, Senko artwork, voices, recordings and native media tools stay separate.

Start with [the verification guide](VERIFY.md) to run the tests without a game installation. See [local inputs](#local-inputs) for the separate files required to work with real assets or build the branded launcher.

For PGST 1.0.2 use **1.5.1 beta** or newer. Start through the updated launcher at least once. Play refreshes the older Senko name package and removes ten incompatible cutscene overrides that could crash the game at the bar. The new package retains the Traditional Chinese corrections from the game update. The artwork, voices and animations are unchanged.

## Character name

1. Close PGST, then open **Custom assets → Character name**. Enter up to 16 characters. The board on the left previews the spelling. Short names are easier to read in the game.
2. Click **Apply** and then **Play** in the launcher. The same spelling appears on the scoreboard and in the supported dialogue, descriptions and credits across 15 languages. The game fonts determine which characters display. Recordings and lettering baked into images or movies stay as they are.
3. To remove just this edit, choose **Use default → Apply** and click **Play** again. This restores Senko when the bundled mod is on, or the original character when using Workshop alone.

Choose **Templates → Create from edits…** to share just the name or a combination of the name and selected media. A checked name produces a version 2 preset for Workshop 1.5.1 or newer. The only new field is a plain UTF-8 `character_name` in the manifest. The recipient's Workshop builds the text overrides locally. A name-only preset contains one manifest and no media. Uncheck the name to export a version 1 media preset for older editors.

When importing, a name that would replace a previous custom name starts unchecked. Tick it to overwrite the current value. **Undo last template** restores both the previous name and the previous media. A later manual edit can make undo unavailable. If game text changes to an unsupported format, the editor preserves your existing layer.

## Sharing and batch export

Open Templates to create a local preset or export a .senkomod file. Use Ctrl or Shift to select rows and Ctrl+E for batch export. The visible search, selection, whole category and replacements can be exported separately. Each export uses a new directory with game-relative paths.

A .senkomod v1 file is a stored ZIP with a UTF-8 manifest.json and media/<asset key> entries (PNG, PCM WAV or MP4). Only selected Workshop edits are included. No paths to the sender's files, game containers or executable dependencies are needed. Editors can inspect the game build, target keys, media types and SHA-256 hashes. Hashes check integrity and do not authenticate authors. Open files from trusted sources. Make sure you have permission to share any included media.

Drop a preset on the Workshop or open Templates. Select an asset and compare both versions before choosing what to apply. Matching edits are skipped by default. Applied entries are merged in a single transaction. You can undo the last template while the installed set still matches and its cache is present. Local presets are stored in Templates beside the launcher. Templates from legacy caches use the decoded previews for images and audio. Templates contain Workshop overrides only. A preset from an earlier build can be imported if its asset keys and media types still match. The editor checks dimensions, audio format and movie timing before applying the selected entries.

The editor now accepts RGB frames with padded rows. T_EVENT_010_090 (1320 × 600) can have 3,984 bytes per row for 3,960 bytes of RGB pixels. The preview copies only the visible pixels and keeps the original dimensions. Run `python -m unittest -v` to exercise the padded, tightly packed and odd-width cases.

## Use it

1. Close the game. To use the existing Senko mod, start it once from the launcher and complete its usual first-run setup.
2. Open **Custom assets**. The first scan reads a clean copy of the game packages into a cache beside the distribution. Keep several GB free. On the reference build this gives 1,037 images, 890 sounds and 85 videos. The scan shows elapsed time, progress by stage and transfer or file counts. Cancel closes the scan without activating partial results.
3. Search by the game path or file name. **Export original** saves PNG, WAV or the original MP4. It always reads the stock files.
4. **Replace asset** opens a file picker. The editor converts the input, decodes it, builds the independent overlay and checks the repacked bytes. A failed conversion leaves the active patch in place. Switch between **Original** and **Custom** to compare.
5. Filter **Replaced** to see installed changes. **Restore** removes one change. **Restore all originals** removes the entire Workshop layer. The main Senko mod may still override a restored item. Use the launcher's normal Play button to start Steam.
6. Remove custom replacements before disabling the entire Senko mod. Close the game before every write. Keep the editor, the launcher and their cache on the same drive if possible.

## Steam updates

Let Steam finish updating first. Launch Workshop again after any change to the installation. On a Steam library path the editor checks the app ID, install folder, build and update state. The five game packages determine which cache to use. A new Steam label alone can reuse the existing index. New package contents get a separate cache and a fresh scan of assets and movie timelines.

Workshop supports compatible changes to the current PGST package layout. It verifies the container version, mount point, package table and movie index. A different layout, an interrupted download or additional game packages in the root can block editing. A matching format does not guarantee that every future game update will work.

Save a .senkomod before changing folders and keep the previous Cache and Templates directories. When Workshop detects an earlier layer, it offers to rebuild compatible edits using the original cached media. A successful rebuild saves the old layer outside Paks. If a file has changed format or a cache is missing, you can move the verified layer to a backup and import your saved preset. This recovery option is also available when the new catalogue cannot be read. It stays disabled while Steam updates the installation.

The launcher verifies the Workshop layer against the local game packages before starting the game. A new layer includes a workshop.check record with hashes of the original packages, the three replacement files and their manifest. Older layers without a verification record must be rebuilt before use. The launcher checks the named layer before removing its bundled name override. It reinstalls the appropriate bundled translation on the next Play after a reset. The bundled Senko mod has separate compatibility checks and stays suspended on an unknown executable or game packages. A matching Workshop layer can still run independently.

If a power cut interrupted a commit, inspect Content/.senko-open-write and its previous folder before removing the lock. Keep the previous layer while investigating.

## Media rules

- PNG, TGA, JPG, WebP, BMP or TIFF → the original texture canvas, format and mip levels. Keep alpha. Texture arrays are vertical sheets in their original order and dimensions. PNG is an 8-bit view of HDR/float data. Normals, post-process lookup tables and packed channels need suitable source art.
- WAV, FLAC, MP3, OGG, Opus, M4A or AAC → the original Bink Audio sample count, channels and sample rate. Short audio is padded and long audio is cut. Choose a full-length file for a loop.
- MP4, MOV, WebM, MKV or AVI → H.264 Main with the stock frame count, rate, dimensions, time base and audio layout. Timing is fitted to the original slot. A silent replacement keeps the original soundtrack if present. A source with green-screen footage needs a compatible matte. Original media is never re-encoded on export except for decoding the game textures and audio.
- Workshop handles game media. Engine and editor content, code, meshes and arbitrary packages are outside its scope. No online services are required for editing.

## Run from source

Use a 64-bit Python 3.11 environment on Windows. In the source folder run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe main.py --lang 1
```

The game argument is optional. A directory picker is shown when it is absent. Use --lang 0 for Russian. All other languages currently use English inside Workshop. The native menu keeps the previous 15 languages. The cache path can be set via --cache or SENKO_CACHE. Only one Workshop window runs per Windows session. Launching it again signals the open window. A separate operating system lock prevents concurrent writers from building the same index.

### Local inputs

Set SENKO_TOOLS to a directory of trusted local executables or use tools alongside main.py. Use retoc.exe with its UE 5.6 compatible Oodle dependency oo2core_9_win64.dll, repak.exe with V11 support, an FFmpeg build with libx264 and AAC, vgmstream-cli.exe with its runtime libraries and a local binka.dll exporting prism_encode_binka. The encoder entry signature and arguments are in media.py. The Workshop/tools directory in the Windows package is a working local example. Check the redistribution terms of each native dependency before shipping binaries.

The GUI accepts an optional skin folder containing evening.png, fox.ico and the local fonts. Without branded artwork the Python editor falls back to a plain wordmark. Run build-workshop.cmd using the virtual environment. For the integrated build place the resulting SenkoWorkshop directory at Workshop beside SenkoLauncher.exe. Copy tools and optional skin into Workshop. To build the native front end use VS 2022 x64 Build Tools with the Windows SDK. In native run python prepare_native.py with a local 1.5.1 build-input directory containing assets and Payload, including Payload/Classic. Check the 14 private payload files with `python prepare_native.py --check`, then run build-msvc.cmd. Its resource script embeds the separately supplied media. The Python editor can run independently without that payload.

## Contributors

- [malizsencover](https://github.com/malizsencover) created Senko Workshop and maintains the project and its community releases.
- **Hatsune Mikão** traced the PGST 1.0.2 bar crash to ten outdated cutscene overrides and tested the fix.
- **ChatGPT (OpenAI)** contributed through Codex, helping write launcher and editor code, reproduce bugs and build regression tests.

Senko Workshop is an independent fan project. OpenAI has no official role in its releases.

## Source scope

The MIT license covers the project's own code. See [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md) for scope and exceptions. Keep private build inputs and generated files out of source control.
