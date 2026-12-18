# Testing Senko Workshop

## Clean checkout

Use 64-bit Python 3.11 on Windows. A game installation, accounts, saved profiles, network services and Senko media are unnecessary for the unit tests. Install dependencies from the repository root.

    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m unittest -v

The tests use temporary fixtures. They cover template validation, image row padding, media metadata, checksums, exports, stuck locks and recovery from failed imports. The template tests also check that a build failure preserves the previous undo point. A simulated checkpoint write failure must restore the active layer. Steam fixtures cover a changing build label, a changed package, an incomplete installation, rejected layouts, cross-build imports, invalidated checksums, cache locking, cancellation and recovery without a readable catalogue.

## Build the editor

From a command prompt in this directory, activate the virtual environment and build.

    call .venv\Scripts\activate.bat
    call build-workshop.cmd

The result is dist\SenkoWorkshop\SenkoWorkshop.exe. Follow the [local input instructions](README.md#local-inputs) for media tools and optional artwork. The native launcher has an additional, separate build step and needs the matching private resource set. Its build checks fourteen payload hashes.

## Before distribution

Use a disposable game copy and a separate cache. Keep the game closed during asset changes. Keep a copy of your saves outside both directories.

1. Verify the Steam build, original file hashes and stock catalogue. Expect 1,037 images, 890 audio assets and 85 videos on builds 27430232 and 27263398.
2. Open T_EVENT_010_090. Check its full 1320 × 600 frame, including the right edge. Compare a 1440p replacement and original video, an image with transparency and a voice line.
3. Import a trusted preset with all three media types, export it again, undo and reapply. Compare the resulting file hashes. Check selective import followed by a merge and undo.
4. Try a damaged preset on the test copy. Verify that the current edits and their undo point are unchanged. Restore all Workshop edits and compare the original package hashes.
5. Launch via the native menu. Check the drinking animation, rule selection, golden-key dialogue, both voice options and restoration on exit. Repeat on different graphics drivers. A successful unit run alone cannot establish this.
6. Recheck every tracked path and the contents of the source archive before sharing. Exclude all personal data, game files, private build inputs, third-party executables and credentials.

## Character name checks

1. With PGST closed, apply a short name in English. Repeat with a Cyrillic or Japanese name. Reopen Workshop after applying the edit and check the current value. Check invalid markup, a line break and an overlong name.
2. Save a name-only preset. Check that its only file is manifest.json, with version 2 and a character_name. Repeat with three media types included. Unchecking the name should produce a v1 preset with media only.
3. Import over another name. Ensure the incoming name is unchecked by default. Select it explicitly, apply and undo. Reset just the name and verify all other edits remain installed.
4. Check both a Workshop-only setup and a Senko installation upgraded from 1.5.0. With a custom name applied, Play should use SenkoCustom_3_P without SenkoNames_P. After resetting the name, Play should restore SenkoNames_P when the bundled mod is enabled. Inspect the bar and scoreboard in the Steam game. Never mount older CS_* overrides on 1.0.2.
5. Interrupt a trial write before committing. Check that the installed files and the previous template record can still be used. Change the receipt version in the test copy and confirm the launcher refuses to start with an inconsistent layer.

## Steam and launch regression checks

1. From a cold cache, click **Custom assets** five times quickly. Repeat by opening the packaged editor directly five times. Expect one editor and a single active extractor. Check the progress stages, elapsed time, cancel button, focus when reopening, and restart after exit. After a long scan, open Bow A in a normal window and maximize it. The preview, player and action buttons should remain visible in both sizes. The layout tests simulate 520 progress updates in Russian and English.
2. In a disposable installation, change only the build ID. The previous cache should be reused. Mark the Steam update as pending and verify the editor blocks writes.
3. Using a compatible local test package, add one movie to the same mount. Check the separate catalogue, the additional clip and all three asset types in an older preset. Back up the layer and verify its checksums before and after a forced repack failure.
4. Reject a changed layer, an extra container and an unsupported container version. A verified existing layer can be moved to a backup when Steam is idle. The native launcher must suspend the bundled Senko payload on unrecognized content.
5. Retest with a real Steam update as soon as one is available. A simulated update covers package handling, but cannot predict future changes to the engine or gameplay.

## Limits

The original cache is keyed to 27263398. The PGST 1.0.2 build is 27430232. Compatibility depends on the installed content and its layout. Undo depends on the same installation and cache. A pending write lock after an abrupt shutdown requires checking the preserved files before retrying. Do not discard the previous layer while investigating. Templates contain user-supplied media. Checksums verify consistency, and a separate trust decision is needed before opening an unfamiliar file.
