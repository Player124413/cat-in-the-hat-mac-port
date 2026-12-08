# Release design: from GitHub to the full HD game, with nothing left for the player to work out

> **Changed 2026-11-26 (owner's decision):** the HD textures and movies are no longer made on the player's Mac. They are one ready-made download (the pack this Mac plays with, 1.7 GB, `release/hd-pack/cat-hd-pack.zip`), fetched by a **Download HD** button on a screen of its own after the game is built. The sections below about the HD kit, fast and quality passes describe the earlier design and are kept as a record; the tools remain in `tools/hd/`. What is built and tested is in `patches/README.md`, patch 0044. The app needs the address of the hosted zip in `release/hd-pack/source.json` before `tools/package-release.sh` is run; hosting the zip is the owner's own step.

Written 2026-11-26. It replaces the "From download to playing" and "Later" parts of `docs/product.md`; the settings design there still stands. Status: design. What exists today is marked.

## The rule everything follows

**The player makes three choices in total: download, pick their disc, press Play.** Everything else (building the game, fetching the HD kit, making the HD textures and movies, switching them on) happens by itself, with one progress display and no instructions to read.

## What goes on GitHub

| Item | Where | Size | Contains game content? |
|---|---|---|---|
| `Cat-in-the-Hat-Mac-Port.dmg`: the app, signed and notarised with the Developer ID | Release asset | about 200 MB | No |
| `hd-kit.zip`: the upscaling engine (PyTorch, our `upscale.py`, `make_pack.py`, the movie tools) and the AI models, plus our list saying which model each texture gets | Release asset; the app downloads it by itself | about 1 GB | No. Third-party tools and models, each with its licence in the zip |
| The source: our patches, tools, title project, docs | The repository | small | No |
| README with screenshots | The repository's front page | | Screenshots only |

Not on GitHub, ever: the disc image, the recompiled game, the finished HD textures and movies (they are the game's art), the leftover source from the disc, and the current `app/` bundle.

### Why the HD pack is made, not downloaded

The finished pack is 1,608 of the game's own textures and 8 of its movies, enlarged. Uploading it would be publishing the game's artwork under your name, and it is the one part of this project that isn't ours to give out. Making it on the player's Mac from their own disc gives the same pictures, and to the player it is still "it downloaded and set itself up": they never see the difference.

## The player's experience, start to finish

### 1. The GitHub page

One screen tells them what it is, shows it, and has one button. Draft: `docs/github-readme-draft.md`.

### 2. Download and install

They click **Download for Mac**, open the `.dmg`, drag the app to Applications. Because the app is signed with the Developer ID and notarised by Apple, it opens with the normal "downloaded from the internet, open?" question and nothing else.

### 3. First open: one screen, one job

> **Welcome. Add your copy of the game.**
> Drag your Xbox disc image (.iso) onto this window, or choose it.
> *[ Choose disc image... ]*
> You need your own copy of The Cat in the Hat for Xbox. Nothing is uploaded.

Exists in the launcher (wording to be changed).

### 4. One progress screen for everything

After the disc is recognised, a single screen with a checklist. The player does nothing here.

| Step shown | What happens | Time on this Mac (M5 Pro) |
|---|---|---|
| ✓ Checking your disc | SHA-1 of the game's program against the tested list | seconds |
| ● Building the game | Extract, recompile, link | **27 s** from a folder of the disc's files (measured 2026-11-26 with the release's own builder, bare environment). Reading an `.iso` first adds the extraction time, not yet measured |
| ○ Downloading the HD kit | `hd-kit.zip` from our release, with a size and speed readout | depends on their connection; about 1 GB |
| ○ Making HD for the house and the first level | 218 textures | about 7.5 minutes (188 s + 262 s in our logs) |

When the second step finishes, a **Play now** button appears. They don't have to wait for HD.

### 5. Playing while the rest is made

- The house and the first level are HD within about ten minutes of the build finishing, so the first hour of play looks the way yours does.
- The rest of the game's textures (1,389, about 70 minutes on this Mac) and the full-screen pictures (about 12 minutes) are made in level order, so each level is ready before a new player reaches it.
- Movies are made last. Their time isn't measured yet.
- While the game is running, the HD work pauses or runs at a reduced share (the script already has a duty setting) so the frame rate isn't affected. It continues whenever the app is open and the game isn't, and resumes where it stopped after a quit or restart.
- New HD textures are used from the next level load or the next start; no setting to flip.

Slower Macs take longer. The app measures the first batch and shows an honest estimate for the rest.

### 6. Every start after that

The launcher shows a small status line under the Play button until HD is complete:

> HD textures: 61% (levels 1 to 5 ready). Finishing in the background.

Then, once:

> HD textures and movies are ready. You have the full version.

After that the line disappears. Open, Play.

### 7. Control, for the few who want it

On the GAME tab: **HD textures and movies: On / Off**, and in ABOUT: **Pause HD making**, **Remove HD files** (frees the space), **Make again**. Defaults need no visit.

### When something goes wrong

| Situation | What they see | What they do |
|---|---|---|
| No internet when the HD kit is needed | "The game is ready. HD needs a 1 GB download; it will start when you're online." | Nothing. Play now |
| Download interrupted | It resumes by itself | Nothing |
| Not enough disk space for HD (about 3 GB) | "HD needs about 3 GB free. You have (n). The game plays without it." | Free space, or leave it |
| An HD batch fails | That batch is retried once, then skipped and listed in ABOUT | Nothing; the game uses the original texture there |
| Wrong or untested disc, build failure | As in `docs/product.md` | One button each |

## Signing with the Developer ID

Checked on this Mac 2026-11-26: the Keychain has **Apple Development** and **Apple Distribution** certificates for the team. Neither can sign an app for download outside the App Store. That needs a third kind, **Developer ID Application**, which the account holder creates once (Xcode, Settings, Accounts, Manage Certificates, plus button; under a minute).

The pipeline, once that certificate exists:

1. `make_release.py` assembles the `.app` (launcher, builder, compiler, Python, prebuilt runtime, our title project).
2. Sign every executable and library inside it, inside out, with the Developer ID, the hardened runtime and a timestamp. The bundled compiler and Python need two entitlements (run unsigned code they generate; load the libraries beside them); to be confirmed by a real notarisation attempt.
3. Make the `.dmg`, sign it.
4. Submit it to Apple's notary service with `notarytool` (installed here), using a credential stored in the Keychain. Wait for "Accepted", usually a few minutes.
5. Staple the ticket to the `.dmg` and the app, so it opens offline too.
6. Check on a second user account with no developer tools: download, open, full first run from the `.iso`.

Two things to prove rather than assume:

- **The game the app builds on the player's Mac.** It is created locally, so it isn't quarantined, and the linker signs it ad hoc. This should simply run; it has never been tried from a notarised app here.
- **The downloaded HD kit.** A zip the app fetches itself must be unpacked and run by the app. Its executables should be signed and notarised too (same certificate), so macOS has no reason to stop them.

The signature shows the name on the developer account to anyone who looks.

## Fast first, quality after (decided 2026-11-26)

Measured on this Mac (M5 Pro), 24 typical 256x256 textures at full speed:

| Model | Speed | Whole game (about 128 megapixels of originals) |
|---|---|---|
| `pbrify-v4`, the one our pack uses | 35.5 s per megapixel | about 76 minutes |
| `pbrify-rplksrd-v3`, the same author's light model | 4.4 s per megapixel | **about 10 minutes** |

So the app makes everything with the light model first (the whole game is HD about ten minutes after set-up), then replaces each texture with the quality model's version in the background. Comparison picture: `release/hd-fast-vs-quality.png`.

Built so far:

- `tools/hd/make_hd.py GAME_DATA_DIR PACK_DIR [--pass fast|quality|both] [--pause-file ...]`: reads the disc's files, works in level order, resumable, writes progress as JSON lines for the launcher. Tested on 30 menu textures: fast pass 12 s, a second run does nothing, quality pass replaces in place.
- The game uses a folder named `hd` beside its executable when `RECOMP_TEX_PACK` isn't set, and the GAME tab has an **HD textures** row (`hd_textures`). Built; **not yet run** (held while the game was being played on this Mac).

**Built and tested end to end 2026-11-26 (release v0.2-test):**

- The HD kit (890 MB: the engine and three models) is inside the app, not a second download. The app is 1.5 GB; the disk image is 713 MB.
- The launcher, handed the original `.iso`, built the game in 27 s, then started HD making by itself and showed "Making HD textures: 0%, now Global. You can play now."
- Fast pass over the whole game: **694 s (11.6 minutes)** for 1,607 textures, 1.2 GB. Reading the disc first takes about 30 s.
- The game loaded the pack beside it with no setting; HD making paused while the game ran and resumed after.
- `release/Cat-in-the-Hat-Mac-Port.dmg` is signed, notarised (accepted, 0 issues) and stapled. A copy marked as downloaded, with the app copied out of the image, is accepted by Gatekeeper, builds the game and loads the upscaling engine.

Not done: HD movies; a pass with a real mouse in a real window (the screens were captured offscreen); a second user account; the app inside the image carries no stapled ticket of its own (the image does), so a first open with no internet may be refused; presets; our own icon and name.

## Can the pack be rebuilt from the disc alone? Tested 2026-11-26

Yes, with one small open point.

- **Every texture in our pack can be found without playing.** `hd-pack/runtime-tools/blt_keys.py` read all the disc's texture bundles in 15 seconds and named 1,903 textures; all 1,607 files in our pack are among them. (The other 296 are ones we chose not to replace: particles, flat colours.)
- **The whole chain is automatic already:** `blt_keys.py --png` (disc files to pictures), `tools/upscale/classify.py` (which model each gets), `tools/upscale/make_pack.py` (upscale and write the pack). No hand step.
- **Same result:** a sample of 15 hub textures, three from each class, remade from the disc files: 13 are byte-for-byte identical to our pack. Two (the 128x256 lens-flare pictures) differ slightly, by well under one brightness level on average, from identical inputs. Cause not found; most likely the alpha handling in the script changed after `hub-4x` was made. To settle: remake the whole pack once and compare everything.
- Not tested: the 64 full-screen pictures (`r24_pack.py`) and the movies.

## Licences in the HD kit

| Part | Licence | Consequence |
|---|---|---|
| PyTorch, torchvision, spandrel, safetensors, pillow, numpy | BSD, MIT, Apache | Free to redistribute with their notices |
| PBRify models | CC0 | Free to redistribute |
| GTAV rgt-s, Nomos8kSC models | CC-BY 4.0 | Credit the authors |
| UltraSharp V2, Remacri models | CC-BY-NC-SA 4.0 | Credit the authors, non-commercial only, same licence. Fine for a free project; it means the project can never charge |
| Real-ESRGAN (movies) | BSD-3-Clause | Free to redistribute with its notice |

`tools/upscale/models.tsv` has each model's source and checksum; the kit carries a credits file made from it.

## What has to be built, in order

| # | Work | Blocked on |
|---|---|---|
| 1 | Commit our patches on a branch of the Recompose clone (a release only carries tracked files) | **Done**: local branch `cat-in-the-hat-port`, not pushed |
| 2 | Install Rust, fetch the build toolchain, run `make_release.py`, do a first run | **Done 2026-11-26**: `release/catinthehat/The Cat in the Hat.app` (651 MB, ad hoc signed, no game content). Its builder made the game from the disc's files in 27 s and that game runs. Not yet done: the same through the launcher's window, and from an `.iso` (there is no `.iso` in the project, only the extracted files) |
| 3 | Time the game build; fix what the first run turns up | 2 |
| 4 | HD kit: package the upscaler and models; a script that makes a pack straight from the player's disc files (texture keys from the `.BLT` bundles, which `hd-pack/runtime-tools/blt_keys.py` already computes) in level order, resumable | Nothing |
| 5 | Prove a pack made from scratch equals ours, texture for texture | Sample done (13 of 15 identical, see above); the full comparison needs about 90 minutes of this Mac's GPU |
| 6 | Movies: the same, timed | 4 |
| 7 | Launcher: the checklist screen, Play now, the status line, the HD rows, background making with pause during play | 2, 4 |
| 8 | Developer ID certificate; sign, notarise, staple; clean-account test | **Certificate made and app signed 2026-11-26.** Xcode refused to create it ("only the Account Holder", though the account is the holder), so it was made at developer.apple.com from a request generated here; the private key and certificate are in the login Keychain and in `~/Documents/developer-id-request/` (keep that folder private, back it up). `tools/sign-release.sh` signs the 21 programs in the app with the hardened runtime and a timestamp; the signed app still builds the game (26 s). **Notarised 2026-11-26**: `release/Cat-in-the-Hat-Mac-Port.dmg` (369 MB) was accepted by Apple on the first submission, with the two entitlements in `tools/release-entitlements.plist`; stapled; Gatekeeper says "accepted, Notarized Developer ID" for the image and the app. The notary credential is the Keychain profile `cat-notary`. To tidy: the app inside the image was stapled after the image was made, so remake the image from the stapled app and notarise that one. Not done: the clean-account test |
| 9 | An icon of our own; the README with final screenshots; the first release | 8 |

## Screenshots for the page

All taken from our own build with the frame-rate counter off. Each is a picture of the game running, which is normal for a project page; none is an asset file.

| # | Picture | Why |
|---|---|---|
| 1 | Hero: the house's hall in widescreen, HD, effects on | First thing seen; shows it is the real game and looks good |
| 2 | Before and after, split down the middle: Xbox look (1x, 4:3, effects off) against the port | The reason to want it, in one image |
| 3 | A level in motion: the Cat gliding in the clock level | Shows the game itself |
| 4 | Close-up of one HD texture against the original | What "HD" means |
| 5 | The first-open screen ("Add your copy of the game") | Shows how simple set-up is |
| 6 | The progress checklist with Play now | Shows there is nothing to do |
| 7 | The settings window, GAME tab | Shows settings are plain rows, not files |

Pictures 5 to 7 are of our own launcher and can be made as soon as those screens exist; 7 can be made now.
