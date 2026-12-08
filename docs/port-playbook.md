# Playbook: porting another original Xbox game

> **The working version is the kit at `~/xbox-port-kit`** (made the same day, after the owner asked for more than a write-up): `PLAYBOOK.md` there replaces this file, and comes with scripts that make a new project, survey a disc, build, test and check a release, plus references for hooking a game and for every bug the Cat hit. The `xbox-port` skill (`~/.claude/skills/xbox-port`) loads it at the start of the next port. This file is kept as the first draft.

Written 2026-11-28 from the Cat in the Hat port's own records (`docs/bringup.md`, `patches/README.md`, `docs/launch-plan.md`, and the session that found the macOS 13 black screen). It is for the next game, starting with Shadow the Hedgehog. Read it top to bottom once; after that, section 2 (the gates) and section 6 (the release checklist) are the parts to come back to.

**The one-paragraph version.** The Cat went from a disc image to a playable first level in about a day. The other four days went on graphics upgrades, the launcher, the release pipeline, the site and fixing things found late. Almost everything in those four days now exists and can be reused. So the next port is fast if it (1) starts on the current toolkit, in a real fork, (2) builds the fast test loop and the level soak in the first two days, and (3) runs the release checks on the first build, not the last.

## 1. How long the Cat took, and where the time went

| Day | What happened |
|---|---|
| 24 Nov | Setup, toolchain, first recompile (7 s), first link (5 s), logos, menus, hub, first level playable, first renderer fix, sound fixed |
| 25 Nov | Six parallel agents on graphics: widescreen, texture dump and HD loader, upscaling, HD movies, post-processing. First level played by hand. Save crash fixed |
| 26 Nov | Water, flicker and 120 Hz fixes; the fast test loop (`tools/quick.sh`); release pipeline; HD pack download; launcher redesign; first public release (v0.5) |
| 27 Nov | Studio name, domain, site live; promo captures and trailer; stability pass (clean-Mac build, disc inputs, crash banner, log limit, soak) |
| 28 Nov | macOS 13 and 14 virtual machines: black screen on macOS 13 found and fixed. Update check, counting, listings research |

What that says: bring-up is the short part. Budget most of the time for "everything a stranger's Mac needs".

## 2. Before committing to a game: three gates

Do not start real work until all three pass. Each is cheap.

### Gate A. Is it worth doing? (half a day, no code)

- **It must be an original Xbox disc.** Recompose handles nothing else. Check the image has a `default.xbe`.
- **Who else is on it?** Search for an existing port, decompilation or popular emulator mod of this game on any platform. Check the toolkit's own list: `git -C recompose ls-tree --name-only origin/main titles/`. A good existing way to play changes the pitch from "finally playable" to "native, no emulator".
- **How does the owner of the rights treat fan projects?** Look for past takedowns.
- **Is there an audience?** Longplay view counts, an active community, a current film or sequel.
- **Does a PC version exist?** If yes, never claim there is none.

### Gate B. Does the toolkit like it? (two hours)

Run the survey and the first recompile (section 4, steps 1 to 4) and write down:

| Check | The Cat's answer | Worry if |
|---|---|---|
| XDK version and library set | 5659, plain D3D8, not LTCG | LTCG builds, or libraries the toolkit has never seen |
| Middleware | none (no RenderWare) | RenderWare, Havok, Bink or other middleware: more unknowns |
| Kernel imports handled | 118 of 118 | any unhandled import |
| Functions lifted | 5,948 of 5,955, 0 failed | failures, or many unresolved call targets (the Cat had 24, all stubbed) |
| Odd sections | WMADEC (never ran) | codecs or sections the runtime has no code for |
| Size of `.text` | 1.38 MB | much larger is fine, it only means longer builds |

### Gate C. Does it boot? (two days at most)

Stop and decide at the end of day two. The Cat's milestones, as a yardstick: logos on screen in the second run, menus by run 5, first level by run 13, all inside one day. A game that has not reached its menus after two days is a different size of project; decide on purpose whether to go on.

## 3. Day zero: set the project up so nothing has to be redone

Each line here is something the Cat did late or wrong.

1. **Fork Recompose and work on a branch in the fork.** The Cat kept 59 patches against an old upstream commit, as uncommitted changes in an untracked folder, and they sat unpushed for days. Use a real fork (public, which also settles the GPL duty to publish source), commit as you go, push daily. Keep `patches/README.md` style notes as commit messages or a `CHANGES.md`: what, and how it was verified.
2. **Start on the current upstream.** On 2026-11-28 upstream was 662 commits ahead of the Cat's base. Rebase the Cat's still-needed patches onto it first (section 9 lists which matter), and offer the shared ones upstream as pull requests while they are fresh.
3. **One private repo per game for notes, tools and the site; one public repo for players.** Never write player-facing text into the private one. Game files, extracted assets, captures and anything made from the game's code stay out of git (`.gitignore` from the Cat is the starting point).
4. **Write the bring-up log from the first hour.** One entry per run that changed something: what was tried, what happened, the cause. It is what made this playbook possible. When a note turns out wrong, say so in the log rather than deleting it.
5. **Record the disc's fingerprint.** SHA-1 of `default.xbe`, the title ID, the region. Ask early testers for theirs: the Cat still supports only one disc version, and a second region needs its own build of the addresses.
6. **Decide the names once.** Project name, app name, bundle ID, studio. The Cat ended up with three spellings and a bundle ID nobody chose (`org.xboxrecomp.release.catinthehat`). Changing a bundle ID after launch resets players' permissions.
7. **Mark this Mac as the owner's** for counting (`~/Library/Application Support/xboxrecomp/own` exists already) and never fetch release files from GitHub in a test.

## 4. Bring-up: the steps that worked

Paths are relative to the Recompose checkout. `source env.sh` first (it sets the Vulkan SDK, the driver manifest, Java, Ghidra and the Python venv; the Cat's `env.sh` is the template).

1. **Extract the disc** to `game/` and clone it into `games/<Name>` (an APFS clone costs no space).
2. **Name the SDK functions:** `tools.xdk_symbols` with the arm64 `XbSymbolDatabaseCLI` (already built for the Cat).
3. **Make the title project:** `scripts/new_title.py`.
4. **Recompile:** `python3 scripts/recompile.py games/<Name>/default.xbe --work-dir games/_pipeline/<name>/out --project titles/<name> --game-name "<Name>"`. Then configure and build `titles/<name>` against the prebuilt engine (`-DXBOXRECOMP_PREBUILT=<recompose>/build-engine`).
5. **Run, read the log, fix, repeat.** Every run uses a fresh clone of the game folder and fresh save and user folders, muted, window in the background (`tools/run.sh` is the template). Fix one thing per run.
6. **Unresolved call targets** (`[ICALL] unresolved call target`): `tools.seed_from_log`, add to `config/seeds/<TITLEID>.json`, recompile with `--from disasm`.
7. **Script the input** with `RECOMP_INPUT_SEQ` (`<ms>:<button>[:<hold>]`, or `<n>f` holds counted in frames, which repeat exactly). In zsh write `${t}:a`, never `$t:a`.

### Build these two things before anything else (day one or two)

- **A boot-straight-into-a-level hook** in the title project (the Cat's is `CITH_BOOT_LEVEL` in `titles/catinthehat/src/recomp_manual.c`, used by `tools/quick.sh`). Before it, every check walked 4 minutes of logos and menus; after it, 16 seconds. This was the single biggest time saver and it came on day three.
- **The level soak** (`tools/soak.py`): every level, scripted play, fresh saves, reporting deaths, stalls, worst frame and memory growth. It found a 380 MB log file and a list of levels that do not exist on the disc.

### Diagnostics worth knowing by name

| Need | Use |
|---|---|
| A rendering bug, offline and fast | Capture frames with `RECOMP_D3D8_CAPTURE`, replay with `build-engine/src/replay/d3d8_replay` (0.1 s a frame). Colours in the replay tool are wrong on macOS; only the live picture counts |
| What one frame draws into | `RECOMP_HLE_D3D8_TRACE_SWAPS=<n>-<n>` |
| Screenshots from a run | `RECOMP_PRESENT_DUMP`, `RECOMP_PRESENT_DUMP_EVERY_MS`, `RECOMP_PRESENT_DUMP_MAX` |
| Sound without listening | `RECOMP_AUDIO_CAPTURE=<file.wav>` works in a muted run; measure loudness and clipping |
| Did the stick reach the game | `RECOMP_INPUT_LOG=1` |
| A glitch that will not reproduce | Ask the owner for an F11 capture, and compare the counters in the player's real log with a test run's |
| The macOS 13 drawing path on a new Mac | `RECOMP_VK_FIXED_STRIDE=1` |

### Things the Cat learned the hard way about the runtime

- **Sound.** Measure before believing your ears or a "healthy" log line. The Cat had three separate sound bugs that each looked like the last one's fix (3D voices at full volume, streams at the wrong sample rate, missing HRTF). The emulated sound chip (`RECOMP_AUDIO=apu`) was the answer; start there.
- **Resolution scale.** A black screen at 2x was a depth-buffer pairing bug, not what the first note guessed. Read one frame's targets before theorising.
- **Wall-clock scripts drift** by seconds once play starts. Use frame-counted holds for anything that must repeat.
- **A setup problem can look like a toolkit bug.** The first black window was a missing `VK_DRIVER_FILES`.
- **Check what the disc really contains.** The Cat's level numbering has gaps; asking for a missing level hangs on a loading screen.

## 5. Upgrades, in the order that paid off

1. Widescreen with a wider camera (not a stretched picture).
2. Resolution scale, then anisotropic filtering.
3. Texture dump and the HD pack loader, then the upscaled pack as a separate download.
4. Presets (Original, Recommended, Maximum) instead of a wall of settings. "Recommended" picks the scale per Mac.
5. Post-processing only if it is subtle and off by default.
6. HD movies and frame interpolation cost a lot and shipped late or not at all. Do them last, if ever.

Independent pieces like these ran well as parallel agents, each writing up its work in `docs/agents/`. Give each its own checkout, and merge one at a time with a scripted run after each merge.

## 6. The release checklist (run all of it on the FIRST release build)

The Cat published two releases that showed a black screen on macOS 13. Every line below exists because of a real miss.

| Check | How | What it caught on the Cat |
|---|---|---|
| Clean-Mac build | `tools/clean-mac-test.sh <disc>`: no Xcode, Homebrew or developer tools visible | Nothing, which is the point: proof, not hope |
| What players really download | The same tool with a `.zip`, a folder holding the image, a path with an apostrophe, a truncated file, a 7z, a small disk | Zips and folders were refused with a developer's error |
| Minimum macOS of every binary | `vtool -show-build` over every Mach-O in the app | The bundled compiler was labelled macOS 15 |
| **Old macOS, for real** | macOS 13 and 14 virtual machines (the memory note "old-macos-vm-testing" has the recipe) | **Black screen on macOS 13.** Would have hit every player on it |
| Build memory | Sum the build's processes while it runs | 2.8 GB at peak: fits an 8 GB Mac |
| Soak | `tools/soak.py` on the game the release built, HD on | A log that grew 380 MB in 75 s |
| Crash and force-quit | Kill the game, reopen the launcher | Needed a banner and a report button |
| Signature, notarisation, Gatekeeper | `tools/package-release.sh <version>` does all three and stops with a reason | A wrong note said the notary login was missing; it was there (`cat-notary`) |
| Wrong disc | Feed it another game's image and another region's | Needs a plain sentence and "Choose another file" |
| 60 Hz display, sleep and wake, a second display, AirPods mid-game, a Bluetooth controller | By hand, on the owner's Mac | Not done for the Cat before this was written. Do it |
| A person plays start to finish | Record it: it is also the walkthrough video | Not done for the Cat before this was written |
| Outside Macs | 5 to 10 testers, one 8 GB M1, one on real macOS 13 | Not done for the Cat before this was written |

Rules that go with it:

- **Do not publish a build the virtual machines have not run.** If the renderer changed, run them again.
- **Any rebuild means sign and notarise again.** Batch small changes (version name, wording) into one build.
- **Keep the previous image** under its own name until the new one is verified, and name a known-bad one so it cannot be published by mistake.
- **State what was not tested** in the notes for every change. "Verified on this Mac, not on macOS 13" is useful; silence is not.

## 7. What is reusable as it stands, and what still says "Cat"

Reusable with no change: the launcher's shared code (front screen, presets, build screens, crash banner, problem report, update banner: patches 0040 to 0059), the builder's handling of zips, folders and plain errors (0055), the log size limit and Vulkan layer guard (0057), the macOS 13 drawing fallback (0058), the compiler relabel (0051).

Tied to the Cat by name, and to be made game-neutral before the next port (about a day): most of `tools/` (run, quick, soak, play, capture, package-release, clean-mac-test, the promo and trailer scripts, the HD scripts, the update checker), `site/worker.js` and `site/wrangler.jsonc`. In each, the game's name, title ID (`56550028`), paths, the `CITH_` hook names and the site addresses should come from one small per-game settings file. The site needs a page folder per game; the worker's counting already keys on names, so it only needs the game in the path.

Also reusable: the studio site and brand, the privacy and terms pages, `tools/site_stats.py`, the outreach emails and timeline (`docs/outreach.md`), the listings research (`docs/distribution.md`), the trailer pipeline, the launch plan's ten steps.

## 8. Launch lessons

- **Set the launch date early** and work back from it. The Cat had none while a film was sending people to its name.
- **Count from the first public build:** own devices marked, a short link per place a link goes, the update check on. Before that, nobody could say whether 27 downloads were people.
- **Most viewers cannot play it** (they need the disc and a way to copy it). The videos are the product for them; the disc guide decides who gets through.
- **Capture the audience for the next game:** ask "what should we port next?" in the video and on the page.
- **Write every public number once** (build time, size, requirements) in one place and copy from there. The Cat's page, README and emails each said something different.
- **Listings and store rules** are in `docs/distribution.md`. The port trackers are the ten-minute win.

## 9. Before starting Shadow the Hedgehog

Open questions to answer at Gate A (none of these are checked yet):

1. Is the image the **Xbox** version? (The game also shipped on PS2 and GameCube.)
2. Is there already a well-liked way to play it, such as an emulator mod of another version? Then the pitch is "native, no emulator".
3. Is anyone decompiling or recompiling it?
4. How has Sega treated fan ports and mods of this series?

Expect, compared with the Cat: a larger game (more stages, weapons, vehicles, two-player split screen), probably middleware the Cat did not have, licensed vocal music (certain copyright claims on videos), and an audience that is mostly on Windows. Plan a Windows build from the start: the toolkit already makes them.

First jobs, in order:

1. Finish the Cat's launch, or at least get the current test build to outside testers.
2. Gate A research (half a day).
3. Rebase onto current upstream Recompose in a real fork, carrying the patches still needed. Upstream now has its own Mac paths (a native Metal renderer and MoltenVK), a newer launcher layout and movie and sound fixes, so some of ours will be unnecessary and some will need reworking. Run the Cat through the release checklist on the rebased toolkit before trusting it for a new game.
4. Make the tools game-neutral (section 7).
5. Gates B and C on Shadow.
