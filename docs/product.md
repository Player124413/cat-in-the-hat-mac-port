# The product: what someone downloads, and what they do with it

Written 2026-11-26. This is the design for plan phase 6 (packaging). Nothing here is built yet except where it says "exists".

## What it is

**One download: `Cat in the Hat Mac Port.app`, for Apple Silicon Macs on macOS 13 or later.** It contains no game code, art, sound or movies. On first start it asks for the player's own copy of the Xbox disc, builds the game from it on their Mac (a few minutes, once), and from then on it is a normal Mac game with a settings window and a Play button.

- **Who it's for:** someone who owns the 2003 Xbox game and has a disc image of it. They are not expected to use Terminal, know what a recompiler is, or install anything else.
- **What they need:** the disc image (`.iso`, about 1.7 GB) or a folder with the disc's files, and about 3 GB of free space. A controller is recommended; the keyboard works.
- **What they never need:** Xcode, Homebrew, a BIOS file, an emulator.

### Why it is built this way

- The recompiled game is derived from the game's code, so it can't be distributed. It has to be made on the player's Mac from their own disc. Recompose already ships this as a "self-building release" (`recompose/docs/technical/self-build-release.md`, `tools/release/make_release.py`): the app carries a compiler, the pipeline, a prebuilt runtime and a launcher with a first-run screen. We use that, not something new.
- The app we have today (`tools/make-app.sh`) holds game code and stays on this Mac only.

### What is in the download, and what is not

| In the app | Not in the app, and why |
|---|---|
| The launcher (first-run screen, settings, Play) | The game's program, levels, sound, movies: the player's disc supplies them |
| The builder, a compiler (zig), CMake, Ninja, Python | The HD texture pack (1.3 GB) and HD movies (263 MB): they are made from the game's own art, so they can't be shared either. See "Later" |
| The runtime, prebuilt, with all our fixes (patches 0001 to 0039) | The game's icon art: the app needs an icon of our own |
| Our title project: `main.c`, `recomp_manual.c`, settings defaults | The leftover source found on the disc: reference only, never published |
| Licence (GPL-3.0, Recompose's) and a short README | |

Expected size: about 650 MB unpacked (TimeSplitters 2's release is 637 MB, most of it the compiler), about 200 MB as a compressed download.

### Which disc it accepts

The builder refuses any `default.xbe` it doesn't know, and says what it got (title, region, SHA-1). The one image we have tested:

| Image | `default.xbe` SHA-1 |
|---|---|
| The disc this port was made from (title ID 56550028, XDK 5659) | `c2c8aafabefb2ad671fb709f61526bfdb4868f9d` |

Other regions get added as someone with that disc tests them. Until then the message for an unknown disc says exactly that, and how to report it.

## From download to playing

Seven steps, the player's part in bold. The whole thing should take under ten minutes, most of it waiting for one progress bar.

| # | What the player sees | What happens |
|---|---|---|
| 1 | **Downloads the `.dmg` from the release page and opens it.** A window with the app and an Applications shortcut | A signed, notarised disk image, so macOS opens it without the "unidentified developer" block |
| 2 | **Drags the app to Applications and opens it** | Nothing is installed anywhere else yet |
| 3 | The first-run screen: "Your copy of the game. Drop your disc image (.iso) or the folder with the game's files onto this window, or choose it below." Two buttons: **Disc image...** and **Folder...** | Exists in Recompose's launcher. Drag-and-drop and a file dialog both work |
| 4 | **Drops the `.iso`.** A line confirms what it is: "The Cat in the Hat (Xbox). This is the right disc." | The builder checks the SHA-1 before doing any work |
| 5 | A progress bar with plain steps: "Reading the disc", "Translating the game", "Building", "Finishing". A time estimate. A Cancel button | The image is extracted to `~/Library/Application Support/xboxrecomp/builds/56550028/`; the game is recompiled and linked there. Measured for TimeSplitters 2: about 80 s on six cores; ours needs measuring |
| 6 | "Ready. Press Play." The settings window appears with sensible defaults already chosen for this Mac | Defaults below |
| 7 | **Presses Play.** The game starts full screen at the title screen, logos skipped | Saves go to the player's folder, never into the disc image |

Every later start is steps 6 and 7 only: open the app, press Play (or press A on the pad).

### When something goes wrong

Each of these has one screen with one sentence saying what happened and one button saying what to do.

| Situation | What the player is told | The way out |
|---|---|---|
| Not an Xbox disc image, or a different game | "This isn't The Cat in the Hat for Xbox. It looks like: (name found)." | Choose another file |
| The right game, a version we haven't tested | "This is a version of the disc we haven't tested (region, SHA-1)." | A "Copy details" button and where to report it. No build is attempted |
| A PC or PlayStation 2 copy | "This port needs the Xbox version." | Choose another file |
| Not enough disk space | "The build needs about 3 GB free. You have (n)." | Try again |
| The build fails | "The build didn't finish." | "Show the log" opens `build.log` in Finder; "Try again" |
| The disc image is moved or deleted later | "The game's files have moved." | Choose where they are now; nothing is rebuilt (exists in the launcher) |
| A newer version of the app | "This version is newer than the game it built for you." | **Build again**, same disc remembered, saves kept (exists) |
| No controller | A line on the settings window: "No controller found. Keyboard: arrows move, ..." | Nothing to fix; the INPUT tab shows the keys |

### Defaults on first Play

Chosen so the first impression is clean and nothing we know to misbehave is on.

| Setting | Default | Why |
|---|---|---|
| Resolution | 3x on a Retina screen, 2x otherwise | 4x is the player's choice; some rooms cost more than a frame at 4x |
| Widescreen | On | The camera is widened properly; menus stay 4:3 in the middle |
| Full screen | On | It's a console game |
| Smooth motion (120 Hz) | Off | It caused the crate flicker (fixed in patch 0038, but it needs more play time before it is a default) |
| Soft shadows, ambient shading, glow, sharpening | On, at the values in `play/user` today | These are the look we tuned |
| Skip company logos | On | |
| Frame-rate counter | Off | F9 shows it |
| Pause when the window is in the background | On | |
| Button pictures | Auto: PlayStation pictures for a PlayStation pad | |

## Changing settings

### Principles

- **One window, before the game.** Opening the app always shows the settings window with Play as the default button. A player who never touches a setting presses Play and never thinks about it.
- **Plain names, one line of help each.** "Smooth motion (120 Hz)", not `frame_interp`. The help line says what it does and what it costs.
- **Presets first.** Three buttons at the top of the picture settings: **Original** (console look: 1x, 4:3, effects off), **Recommended** (the defaults above), **Maximum** (4x, everything on). Changing any single setting shows "Custom".
- **Everything works from the pad.** Stick or D-pad moves, A changes, shoulders switch tab, Start plays. This exists in the launcher.
- **Nothing needs a file edit.** The `.conf` file stays as the stored form and for power users; every line in it that matters for this game has a row in the window.
- **Changes apply at the next Play.** The window says so once, at the bottom. No setting needs a rebuild.
- **A way back.** "Restore defaults" on every tab.

### The tabs

Recompose's launcher has VIDEO, INPUT, SYSTEM LINK and ABOUT. For this game:

| Tab | Rows | Status |
|---|---|---|
| **PICTURE** | Preset (Original / Recommended / Maximum). Resolution (1x to 4x, with the pixel size it gives on this screen). Widescreen. Full screen. Smooth motion (120 Hz). Frame-rate limit | Rows exist as VIDEO; presets and the renamed labels are new |
| **EFFECTS** | Soft shadows (off / soft / softer). Ambient shading (off / on, strength). Glow. Sharpening. Rim light on characters. Better water. Colour (saturation, contrast, brightness) | The settings all exist in the `.conf`. Which already have launcher rows needs checking against the launcher's VIDEO list; soft shadows, rim light and water are ours and certainly need rows |
| **GAME** | Skip company logos. Pause in the background. Button pictures (auto / Xbox / PlayStation). Frame-rate counter. Reworded Xbox messages (on / off) | Settings exist; rows are new |
| **CONTROLS** | A picture of a pad with what each button does in this game. Rebind any button or key. Mouse look off (the game has no free camera). "Test" shows presses live | Rebinding exists as INPUT; the per-game button descriptions are new |
| **ABOUT** | Version. Where saves are, with "Show in Finder". "Show the last session's log". "Build again". "Choose a different disc". Licence, credits | Partly exists |

SYSTEM LINK is hidden: the game is single player.

### While playing

| Key | Does |
|---|---|
| Start | The game's own pause menu. Its Options (Sound, Vibration, Screen Align) are the console's and stay where they are |
| Alt+Enter | Full screen on and off. A Mac player expects Cmd+F as well: to add |
| F9 | Frame-rate counter |
| F11 | Saves a picture and a capture for a bug report |
| Closing the window | Quits; the game saves at its own save points, as on the console |

A later step is an overlay (hold Start + Select, or F1) to change picture settings without leaving the game. The settings that can change live (effects, sharpening, colour, counter) would apply at once; the rest say "next time you play". Not in the first release.

## What is left to build, in order

| # | Work | Needs |
|---|---|---|
| 1 | A launcher target and defaults for the title | **Done 2026-11-26** (patch 0041): `catinthehat_recomp_launcher`, `src/title_defaults.c` |
| 2 | Rows for our own settings and the presets | **Rows done** (patch 0040: a GAME tab with shadow edges, ambient shading, glow, sharpening, rim light, better water, company logos, pause in the background; checked by offscreen pictures, not yet by hand in a window). Presets, the renamed tabs, hiding SYSTEM LINK and the pad picture are still to do |
| 3 | A release recipe, `config/releases/catinthehat.json`, with the SHA-1 above | **Written** (in patch 0041). Still needed: our patches committed on a branch of the clone, since a release only carries tracked files |
| 4 | Make the release on this Mac and run the whole first-run flow from the `.iso` on a clean user account | **Your OK to install Rust (Cargo) and let `make_release` download zig, CMake, Ninja and Python** |
| 5 | An icon and name of our own (no game art, no logo) | A decision: see below |
| 6 | Sign and notarise, make the `.dmg` | An Apple Developer account (99 USD a year). Without it the player must right-click and Open, and say so in the README |
| 7 | A release page: what it is, what you need, the seven steps, known problems | Where it is hosted is your call |

### Decisions that are yours

1. **Name and icon.** "The Cat in the Hat" is a trademark and the icon in `app/` is the game's art. I'd call the download "Cat in the Hat Mac Port" in plain text with an icon we draw ourselves (a striped hat shape is recognisable, so even that wants a second look), and describe it as an unofficial fan project that needs the original disc.
2. **Whether to publish at all, and where.** A private build for you and people you hand it to needs no Developer account and no page. A public GitHub release needs both to feel finished.
3. **Upstream first?** Most of our patches change shared Recompose code and still need a Windows check before they can go upstream (`patches/README.md` says which). A release can ship from our own branch without waiting for that.

## Later

- **HD textures and movies, made on the player's Mac.** The pack can't be shared, but the upscaling can run locally: a "Make HD textures" button that dumps the textures from the player's own build and upscales them (the tools are in `tools/upscale/`). It takes a long time and several GB, so it is optional and separate from the first build.
- **Other discs** (regions) as they are tested.
- **The in-game settings overlay** described above.
