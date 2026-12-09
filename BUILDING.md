# Building the port's source

This repository holds the Cat in the Hat Mac port's own code: the patches to
Recompose, the Cat's title project, and the build, test and release scripts.
It does **not** contain the game. You need your own legally owned copy of the
Xbox disc, and you need the Recompose toolkit.

## What you need

- **Recompose** at commit **9886402** (github.com/Joshspeakman/recompose)
- The files in this repository
- Your own disc image of the Xbox game, or the folder its files were extracted to
- A Mac for the macOS build. `tools/package-release.sh` says a Mac release
  also needs Xcode, Cargo and a Vulkan SDK (`env.sh` sets `VULKAN_SDK`).

## The pieces

| Here | Goes into Recompose | What it is |
|---|---|---|
| `patches/combined/recompose-port-changes.patch` | applied on top of 9886402 | Every change the port makes to Recompose (runtime, renderer, launcher, builder, release tools), including the Cat's release recipe `config/releases/catinthehat.json` |
| `patches/00*.patch`, `patches/00*.diff` | history only | The same changes as separate, numbered fixes, with notes in `patches/README.md`. Use the combined patch to rebuild; some of the numbered ones no longer apply cleanly. |
| `title/catinthehat/` | `titles/catinthehat/` | The Cat's title project: `CMakeLists.txt`, `src/main.c`, `src/recomp_manual.c`, `src/title_defaults.c`. The game code the recompiler generates goes in `titles/catinthehat/src/recomp/gen/`, which is not in this repository. |

## Steps

1. **Get Recompose and apply the port's changes:**

   ```bash
   git clone https://github.com/Joshspeakman/recompose.git recompose
   git -C recompose checkout 9886402
   git -C recompose apply ../patches/combined/recompose-port-changes.patch
   ```

2. **Add the title project:** copy `title/catinthehat/` to `recompose/titles/catinthehat/`.

3. **Recompile your disc's program.** From the playbook in `docs/port-playbook.md`,
   put the extracted disc in `recompose/games/CatInTheHat/`, then in the Recompose clone:

   ```bash
   python3 scripts/recompile.py games/CatInTheHat/default.xbe \
       --work-dir games/_pipeline/catinthehat/out \
       --project titles/catinthehat --game-name "The Cat in the Hat"
   ```

   `config/seeds/` in this repository and in Recompose list a few extra
   indirect-call targets found while bringing the game up.

4. **Build the title** against Recompose's prebuilt engine. This is the
   command recorded in `docs/bringup.md`, run in `recompose/titles/catinthehat`:

   ```bash
   cmake -S . -B build/Release -G Ninja -DCMAKE_BUILD_TYPE=Release \
       -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
       -DXBOXRECOMP_PREBUILT=<recompose>/build-engine
   cmake --build build/Release
   ```

   The output is `titles/catinthehat/build/Release/catinthehat_recomp`.

5. **Make a downloadable release** (a self-building Mac app that asks the
   player for their own disc). `tools/package-release.sh <version>` runs
   `python3 -m tools.release.make_release config/releases/catinthehat.json ...`
   in the Recompose clone, then signs and notarises the image. Signing and
   notarising need your own Apple Developer ID; the script's ID is the port
   author's.

## Android (experimental)

Android uses a different, currently available Recompose base and carries its own
merged patch. See [docs/android.md](docs/android.md) for the pinned base,
preparation script, touch controls, adaptive quality, benchmark and validation
limits. In short:

```bash
tools/android/prepare_recompose.sh
```

## Not in this repository

The game's program, recompiled game code, disc files and extracted assets, HD
texture packs made from them, build output, and credentials. See `.gitignore`.
