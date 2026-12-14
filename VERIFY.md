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

The result is dist\SenkoWorkshop\SenkoWorkshop.exe. Follow the [local input instructions](README.md#local-inputs) for media tools and optional artwork. The native launcher has an additional, separate build step and needs the matching private resource set. Its build checks twelve payload hashes.

## Before distribution

Use a disposable game copy and a separate cache. Keep the game closed during asset changes. Keep a copy of your saves outside both directories.

1. Verify the Steam build, original file hashes and stock catalogue. Expect 1,037 images, 890 audio assets and 85 videos on build 27263398.
2. Open T_EVENT_010_090. Check its full 1320 × 600 frame, including the right edge. Compare a 1440p replacement and original video, an image with transparency and a voice line.
3. Import a trusted preset with all three media types, export it again, undo and reapply. Compare the resulting file hashes. Check selective import followed by a merge and undo.
4. Try a damaged preset on the test copy. Verify that the current edits and their undo point are unchanged. Restore all Workshop edits and compare the original package hashes.
5. Launch via the native menu. Check the drinking animation, rule selection, golden-key dialogue, both voice options and restoration on exit. Repeat on different graphics drivers. A successful unit run alone cannot establish this.
6. Recheck every tracked path and the contents of the source archive before sharing. Exclude all personal data, game files, private build inputs, third-party executables and credentials.

## Steam and launch regression checks

1. From a cold cache, click **Custom assets** five times quickly. Repeat by opening the packaged editor directly five times. Expect one editor and a single active extractor. Check the progress stages, elapsed time, cancel button, focus when reopening, and restart after exit. After a long scan, open Bow A in a normal window and maximize it. The preview, player and action buttons should remain visible in both sizes. The layout tests simulate 520 progress updates in Russian and English.
2. In a disposable installation, change only the build ID. The previous cache should be reused. Mark the Steam update as pending and verify the editor blocks writes.
3. Using a compatible local test package, add one movie to the same mount. Check the separate catalogue, the additional clip and all three asset types in an older preset. Back up the layer and verify its checksums before and after a forced repack failure.
4. Reject a changed layer, an extra container and an unsupported container version. A verified existing layer can be moved to a backup when Steam is idle. The native launcher must suspend the bundled Senko payload on unrecognized content.
5. Retest with a real Steam update as soon as one is available. A simulated update covers package handling, but cannot predict future changes to the engine or gameplay.

## Limits

The reference build is 27263398. Compatibility depends on the installed content and its layout. Undo depends on the same installation and cache. A pending write lock after an abrupt shutdown requires checking the preserved files before retrying. Do not discard the previous layer while investigating. Templates contain user-supplied media. Checksums verify consistency, and a separate trust decision is needed before opening an unfamiliar file.
