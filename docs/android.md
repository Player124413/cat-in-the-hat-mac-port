# Android port

This is an **experimental Android bring-up** of the same native Recompose port.
It does not emulate the Xbox and does not include the game. The APK carries the
engine; the player's own Xbox disc is checked, lifted and compiled on the
device into `libgame.so`.

## What is implemented

- Android SDL3 launcher and first-run on-device build, from Recompose's Android
  branch, merged with the Mac port's runtime and title changes.
- Cat in the Hat title target produces the Android `libmain.so` / `libgame.so`
  pair rather than a desktop executable.
- A normal launcher after setup: **Play**, **Change game**, and **Touch
  controls**.
- A touch-layout editor with drag, resize, mirror, reset, apply, and three named
  profile slots. Layouts use `id:x:y:size` records and follow screen rotation.
- Runtime adaptive quality: **Automatic** or **Off**, with a 30–144 fps target.
  Automatic starts on full quality. Three slow half-second measurements engage
  the performance tier after warm-up; sustained measurements above 108% of the
  target restore it. A cooldown prevents rapid switching.
- The performance tier disables only optional work: AO, bloom, sharpening, rim,
  the CPU soften pass, water refraction, and generated interpolation frames.
  It does **not** resize render targets or change the game's logic.
- A 30- or 60-second diagnostic benchmark. It writes
  `<settings-name>.benchmark.txt` beside the game's settings without pausing or
  quitting the game.

Android defaults are native resolution scale, anisotropy 4, post-soften off,
sharpen 0.20, box resolve, soft shadows off, adaptive quality automatic, and a
60 fps target. These are starting points, not a measured performance guarantee.

## Prepare Recompose

The Mac instructions' historical commit `9886402` is not available from the
current public Recompose remote. The Android patch instead pins the verified
base `aff709ac69e35d4b66b614d07ae90714f80791fd` and includes the merged Android
and Mac-port runtime changes:

```bash
tools/android/prepare_recompose.sh
# default: build/recompose-android
# or: tools/android/prepare_recompose.sh /tmp/cith-android
```

The script clones Recompose, checks out that base, applies
`patches/android/recompose-android-changes.patch`, copies `title/catinthehat/`,
and initializes the native submodules. It refuses to overwrite an existing
destination. Do not use `git apply --3way` for a first application.

## Build an APK

A Linux/macOS build host needs a JDK, Android SDK build tools/platform 34+, an
Android NDK, CMake, Ninja, and the Android dependencies fetched by Recompose's
`tools/android/fetch_deps.py`. The renderer requires Vulkan 1.3 on the device.

From the prepared tree, using Recompose's Android recipe workflow:

```bash
python3 tools/android/build_apk.py \
  --project titles/catinthehat \
  --package org.xboxrecomp.catinthehat \
  --label "The Cat in the Hat" \
  --recipe config/releases/catinthehat.json
```

The exact output path is printed by the script. Install with
`adb install -r <apk>`; `-r` preserves the app's data and saves. The first launch
asks for the game folder or disc image, then builds the title on the phone.

## GitHub Actions and packaging smoke test

`.github/workflows/android-apk.yml` has two gates: it first runs the real
`build_apk.py` / `make_kit.py` / `make_apk.py` packaging path against deterministic
SDK, NDK, compiler, signing, and linker stubs; then it fetches the Android
runtime dependencies, makes a real arm64-v8a APK, verifies its ZIP contents,
16 KB library alignment, signature, and manifest with Android SDK tools, and
uploads the APK as a short-lived workflow artifact. No disc image or lifted
game sources are needed in either job.

Run the offline packaging smoke test locally after preparing Recompose:

```bash
python3 tools/android/test_build_apk_stubs.py \
  --toolkit build/recompose-android
```

The stub test checks end-to-end orchestration and package layout only. Its
compiler, Android tools, libraries, signature, and APK bytes are synthetic; it
does not validate native compilation, cryptographic signing, Java correctness,
a device install, Vulkan, or FPS. Only the second Actions job uses the real SDK,
NDK and dependencies, and even that job does not run on a device.

## Validation status

The merged runtime has been built headlessly on Linux. All 31 runnable tests
pass, including new touch-layout, settings round-trip, and adaptive-quality /
benchmark tests; `d3d8_replay` is skipped without a Vulkan device. That build
has no renderer because DXC headers are unavailable in the validation sandbox.

The Android SDK, NDK, JDK and `adb` are not available in that sandbox, so the
Java sources, APK packaging, on-device lift/compile, Vulkan rendering, touch
input and sustained frame rate have **not** been verified there. Do not treat
this as a release-ready APK or a claim of 60 fps.

Useful device logs:

```bash
adb logcat -s xboxrecomp xboxrecomp-build
adb pull /storage/emulated/0/Android/data/org.xboxrecomp.catinthehat/files/xboxrecomp.log
```

Never commit a disc image, extracted game files, lifted code, `libgame.so`,
signing keys, or benchmark logs containing private paths.
