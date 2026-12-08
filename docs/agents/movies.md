# Movies: what is on the disc, how they play, and an HD replacement path

Agent report, 2026-11-24. The working files are in `movies-work/`, which git ignores. Everything ran on this Mac, using only the user's own disc files (`game/FMV/*.xmv`). Nothing was uploaded, and no outside copy of any logo or trailer was used. The runtime (`recompose/`) was read but not changed, built or run for this work. The player change below is a draft diff that has **not been built or tested**.

**Summary.**
- **Today in the port:** the eight movies play through the title's own recompiled WMV2 decoder and the overlay. FFmpeg is installed and would be found, but Cat never reaches the runtime's XMV player.
- **Bake-off result:** Real-ESRGAN `realesr-animevideov3` (ncnn) is best for the CG and logo movies. `realesr-general-x4v3` at denoise 0.5 (PyTorch MPS) is best for the two film-sourced ones. Apple's VideoToolbox super-resolution flickers on grain, and `realesrgan-x4plus` is too slow (about 9 h for the set) without being better.
- **Produced:** all eight replacements are in `movies-work/final/<name>.mp4`: 2560x1920 HEVC Main10, with the original audio as bit-exact ALAC. They took 24 minutes in all, and each was checked for completeness and sync.
- **Still needed to use them:** the player change in §4, which is a draft diff, unbuilt and untested.

## 1. The eight movies

All eight are XMV files with WMV2 video (FFmpeg decoder `wmv2`) at 640x480, square pixels shown at 4:3. Audio is 16-bit PCM stereo. Bitrates run from 2.0 to 2.7 Mbit/s, so every file shows WMV2's usual faults: 8x8 blocking in gradients and dark areas, mosquito noise around edges, and smearing in fast motion. Frame counts come from decoding every frame. The "grid" is the frame rate the timestamps sit on. Some files repeat a frame by holding its timestamp instead of storing a copy, so their time slots outnumber their stored frames.

| File | Length | Frames stored / time slots | Grid | Audio | Size, bitrate | Content and defects |
|---|---|---|---|---|---|---|
| Universal.xmv | 20.83 s | 625 / 625 | 30.000 fps | 44.1 kHz | 7.0 MB, 2.69 Mbit/s | Universal Pictures CG globe logo from a film or video master. **Interlaced, top field first**: on fast motion there is field combing (idet: 439 TFF, 27 BFF, 158 progressive). The flare is heavily blocked. The "© 1997 Universal City Studios" line is tiny and smeared. |
| VUG.xmv | 7.03 s | 174 / 210 | 29.97, with holds of 433 and 837 ms | 44.1 kHz | 2.2 MB, 2.45 Mbit/s | Vivendi Universal Games: a flat 2D text logo on white that fades to dark at the end. Clean source. |
| dreamworks.xmv | 21.22 s | 634 / 636 | 29.97 | 48 kHz | 7.1 MB, 2.66 Mbit/s | DreamWorks SKG logo from film: clouds, the moon, the boy fishing, the wordmark. Film grain, with strong blocking in the blue sky gradients. |
| magenta.xmv | 11.68 s | 236 / 351 | 30.000, with a 3.83 s hold | 44.1 kHz | 2.9 MB, 1.98 Mbit/s | Magenta Software developer logo: clean 3D CG on white, fading out. |
| intro1.xmv | 71.07 s | 2127 / 2127 | 29.97 | 48 kHz | 23.5 MB, 2.64 Mbit/s | Pre-rendered CG intro: a red and white swirl tunnel, and the Cat's gloved hand holding papers with the game logo. |
| teaser.xmv | 93.09 s | 2760 / 2789 | 29.97 | 44.1 kHz | 28.7 MB, 2.47 Mbit/s | Live-action film trailer, **letterboxed**. The picture is 638x352 at (2,64), about 1.85:1. There is heavy blocking in motion, and faces are soft. |
| Win100.xmv | 18.71 s | 555 / 561 | 29.97 | 44.1 kHz | 6.2 MB, 2.66 Mbit/s | Pre-rendered CG ending for 100%: soft green and magenta scenes with sparkles, and a crab padlock. |
| WinNormal.xmv | 25.06 s | 652 / 751 | 29.97 | 44.1 kHz | 6.7 MB, 2.14 Mbit/s | Pre-rendered CG ending: the Cat on a light grey floor, then "THE END" in 3D letters. |

That is 268.7 s in all: 7763 stored frames and 8050 time slots at constant rate. Every file except Universal is progressive. Contact sheets are in `movies-work/frames/sheet_<name>.png` and single frames in `movies-work/frames/<name>_0..5.png`. Lossless copies (FFV1 video plus the PCM copied bit for bit, original timestamps) are in `movies-work/lossless/<name>.mkv`.

### How they play in the port today

The existing logs (`docs/bringup.md` runs 02 and 03, and later runs) show all eight movies playing. No new scripted run was needed, and none was made. The logs contain **no `[XMV]` lines**. They show the overlay path instead: `[HLE-D3D8] overlay surface 0x014187F0: format 0x24 640x480 pitch 1280 … shown`, followed by "updates the video overlay without swapping". So Cat runs **its own recompiled XMV/WMV2 decoder**. It writes YUY2 into a 640x480 texture and shows it through `D3DDevice_UpdateOverlay` (`hle_d3d8.c`: `overlay_from_surface` at line 6102, UpdateOverlay at line 6171). The runtime's own XMV player is not involved.

- **FFmpeg**: the engine would find it without any setting. `build-engine/build.ninja` bakes in `XMV_FFMPEG_BIN="/opt/homebrew/lib"`, and `src/video/xmv_decode.c` loads `libavcodec` and the others from there with `dlopen`, after checking `RECOMP_FFMPEG_DIR`. Cat never reaches that code, for two reasons:
  1. None of Cat's XMV functions are bound to HLE names: XbSymbolDatabase does not cover XMV, and there is no `config/extra_symbols/56550028.json`.
  2. The host player in `src/hle/hle_xmv_play.c` is `#if defined(_WIN32)` only (lines 25–458). On macOS its stubs return 0, so even a bound title would be told each movie is over at once.
- **What playback needs** (and the draft below does): name the five XMV entry points, make `hle_xmv_play.c` build on POSIX, and add the replacement branch.

### Cat's movie player (from the disassembly)

`scripts/section_calls.py` finds five calls into the XMV code section (0x001BD640..0x001E5374). All of them come from the title's movie routine at 0x000F6640:

| Address | Offset in section | Args (bytes) | What it is |
|---|---|---|---|
| 0x001BD74D | +0x10D | 12 | Create(0, path, &handle). A zero handle makes the title skip the movie; it is not fatal. |
| 0x001BDD75 | +0x735 | 8 | GetStreamInfo(handle, &desc). Reads **width at +0 and height at +4**, then calls `D3DDevice_CreateTexture2(w, h, 1, 0, YUY2, pool 3)`. Reads the audio stream count at +0xC. |
| 0x001BDDE2 | +0x7A2 | 20 | CreateAudioStream(handle, 0, 0, 0, NULL), called only when the audio count is above 0. Under the HLE the count is 0, so it is not called. |
| 0x001BDF61 | +0x921 | 16 | Update / GetNextFrame(handle, surface, &status, 0) |
| 0x001BDC91 | +0x651 | 4 | Destroy |

The title's loop runs until the status is 2 or 3, or until a skip press. Each pass makes these calls, in order:

1. Update
2. `GetOverlayUpdateStatus` (0x171760)
3. Input checks, once the pass counter is past the routine's second argument
4. `BlockUntilVerticalBlank` (0x16AEE0)
5. `UpdateOverlay` (0x171780)

There is no Start call. **What the title relies on:**

- The width and height from GetStreamInfo. These size the texture it creates, so they must stay 640x480.
- The audio stream count (the HLE reports 0; the sound plays on a host voice).
- The Update status codes.

It never asks for duration, frame count or frame rate. UpdateOverlay runs once per vertical blank, not once per new frame.

## 2. Upscaling bake-off

### Test clips

Each clip is 5–6 s, cut from the lossless copies into `movies-work/clips/<clip>/src.mkv` (FFV1). Contact sheets are in `clips/sheet_<clip>.png`.

| Clip | From | Class |
|---|---|---|
| `live` | teaser 21–27 s, 180 frames | live-action film, faces, motion blocking |
| `cg` | intro1 38–44 s, 180 frames | pre-rendered cartoon CG with text (the game logo) |
| `film` | dreamworks 15–21.5 s, 185 frames | film-sourced logo: grain, gradient blocking, serif wordmark |
| `flat` | VUG 1–7 s, 156 frames | flat 2D text logo on white |
| `inter` | Universal 3–9 s, 180 frames | interlaced CG flare, deinterlaced first (`bwdif=mode=send_frame:parity=tff:deint=all`) |

### Candidates

Every candidate goes to 4x (2560x1920). The bake-off encodes with x264 crf 8 4:4:4 10-bit, so the encode does not hide differences. Scripts: `movies-work/tools/bakeoff.sh`, `torch_sr.py`, `vtsr/vtsr.swift`.

| Key | What | How it runs |
|---|---|---|
| `lanczos` | FFmpeg: `hqdn3d=1.5:1.5:4:4, deblock=weak:8, scale=lanczos, cas=0.5` | CPU |
| `anv3` | Real-ESRGAN `realesr-animevideov3-x4` | ncnn-vulkan (MoltenVK), official macOS build |
| `x4plus` | Real-ESRGAN `realesrgan-x4plus` (the big RRDB model) | ncnn-vulkan; 30–60-frame windows only, because of its speed |
| `gen05`, `gen02` | Real-ESRGAN `realesr-general-x4v3`, denoise strength 0.5 / 0.2 (the reference blend with `-wdn`) | PyTorch 2.15 MPS fp16, via spandrel, `weights_only=True` |
| `vtsr` | Apple VideoToolbox `VTSuperResolutionScaler` (macOS 26, 4x, temporal: uses the previous frame and the previous output) | system framework, `tools/vtsr/vtsr` |

**SeedVR2 was researched and not tried.** It is a one-step diffusion video restorer (3B/7B, Apache-2.0) and supports MPS through ComfyUI. Even the 3B model is 3.4 GB (fp8/GGUF Q8) to 6.8 GB (fp16), and it needs ComfyUI plus its Python stack. Published reports put it at seconds to tens of seconds per 1080p frame on Apple Silicon, with BlockSwap unavailable on macOS. At even 5 s a frame, 8050 frames is about 11 h on a shared 24 GB machine: far outside the 2 h budget, and too heavy alongside the other agents. It would be the next thing to try on the teaser alone, on a quiet machine. Video2X has no native Apple Silicon build, and venhance only wraps the same ncnn binary.

### Speed

Speed is in seconds per output frame, end to end: decode, upscale, and the bake-off's x264 encode at 2560x1920. The GPU was shared with the texture agent's PyTorch bake-off for most of this, so the first `anv3` and `gen05` figures are the contended ones.

| Method | s/frame | Whole set, 8050 frames |
|---|---|---|
| lanczos | 0.03–0.06 | 4–8 min |
| vtsr | 0.10–0.12 | 13–16 min |
| gen05 / gen02 | 0.12–0.14 (0.26 contended) | 16–35 min |
| anv3 | 0.15–0.28 | 20–38 min |
| x4plus | 4.0 | **about 9 h**: ruled out for the full set |

### What the comparisons show

All comparison images are 640x480 crops at 1:1 output pixels, with the source upscaled bicubic for reference. They are in `movies-work/clips/`. "Flicker" is the mean frame-to-frame change of high-pass luma over 9 frames: lower is steadier. The bicubic source is the floor.

| Image | Content | Flicker (src / lanczos / anv3 / x4plus / gen05 / vtsr) | Verdict |
|---|---|---|---|
| `compare_live_60.png`, `compare_live_30.png` | teaser faces (woman, boy) | 0.28 / 0.49 / 0.52 / 0.94 / 0.51 / 1.08 | **gen05.** Faces stay true, blocks are gone, a little real sharpening. Lanczos is faithful but soft and blocky. anv3 turns skin to paint and draws ink lines (cartoon look). x4plus is waxy. vtsr is the sharpest but adds a fine screen-door texture to skin and hair, and flickers twice as much. gen02 keeps more noise and flickers more. |
| `compare_film_120_wordmark.png` | DreamWorks wordmark on the blue sky | 0.11 / 0.25 / 0.32 / – / 0.57 / 0.58 | **gen05** for film: crisp serif letters, deblocked sky, grain kept as grain. anv3 is cleaner but flattens the sky to a plastic gradient. The higher gen05 number is preserved film grain, not instability. |
| `compare_film_60_clouds.png` | dark night sky | 0.01 / 0.05 / 0.04 / – / 0.06 / 1.80 | vtsr fails here: blotchy brightening that crawls. The others are steady. |
| `compare_cg_95.png`, `compare_cg_95_hand.png` | game logo on the paper; the gloved hand and cuff | 0.11 / 0.22 / 0.28 / 0.48 / 0.37 / 0.37 | **anv3.** Clean, legible "THE CAT IN THE HAT" with flat colour and solid edges. gen05 and x4plus mangle the small "THE", and vtsr leaves a cyan halo and blocks. |
| `compare_flat_120.png` | VIVENDI UNIVERSAL letters | 0.13 / 0.20 / **0.12** / 0.15 / 0.21 / 0.22 | **anv3.** Crisp vector-like edges, no ringing, steadier than the source. x4plus is close but puts a dark fringe on the V. |
| `compare_inter_90.png` | Universal globe flare after bwdif | 0.65 / 0.98 / **0.65** / 2.23 / 0.91 / 2.46 | **anv3.** Smooth, keeps the soft light rays, and is as steady as the source. x4plus and vtsr invent hard edges that boil from frame to frame. |

**Overall:** no single model wins everywhere. `realesr-animevideov3` is clearly best for the CG and logo content (six of the eight files). `realesr-general-x4v3` at denoise 0.5 is best for the two film-sourced files. Apple's VT super-resolution is fast and impressive on stills, but it flickers on grain, noise and dark areas, so it is not recommended for these sources. The big `realesrgan-x4plus` is 15–30 times slower and not better on any clip.

## 3. Recommended pipeline

### Per movie

| Movie | Method | Pre-processing |
|---|---|---|
| Universal | anv3 | bwdif TFF deinterlace (to 30 progressive frames), then constant 30 fps |
| VUG, magenta, intro1, Win100, WinNormal | anv3 | constant frame rate on the file's grid (held frames repeated) |
| dreamworks | gen05 | constant 29.97 |
| teaser | gen05 | constant 29.97; only the 640x352 picture is upscaled, then padded back to 2560x1920 with pure black bars (so the bars carry no model noise and 27% fewer pixels are processed) |

### Output format

- **Video:** `final/<name>.mp4`, HEVC Main10 (x265 preset medium, crf 16, `hvc1` tag so macOS/AVFoundation plays it too), 4:2:0. BT.709 matrix, primaries and transfer, tagged limited range. The 601 source is converted once by FFmpeg's scaler, on the way to 709.
- **Audio:** the disc's PCM as **ALAC** in the same MP4. Decoded to PCM, its MD5 equals the MD5 of the PCM in the original `.xmv` (`tools/verify.sh` checks every file).
- **Timing:** video and audio both start at 0. Each movie is constant frame rate on its own grid (30 or 30000/1001). Snapping the original timestamps to that grid moves no frame by more than 4 ms.

### Commands

These are in `movies-work/tools/final.sh`. Each run ends with `verify.sh` and appends a line to `final/log.tsv` and `final/verify.txt`.

```sh
cd ~/cat-in-the-hat-port/movies-work
for n in VUG magenta Universal Win100 WinNormal intro1; do tools/final.sh "$n" anv3; done
for n in dreamworks teaser; do tools/final.sh "$n" gen05; done
# lighter 1920x1440 set (from the same 4x result, Lanczos down): writes final/<name>_1440.mp4
for n in VUG magenta Universal Win100 WinNormal intro1; do tools/final.sh "$n" anv3 1440; done
for n in dreamworks teaser; do tools/final.sh "$n" gen05 1440; done
```

The ncnn binary works on files, so the `anv3` path extracts PNGs and upscales them in chunks of 300. At most about 2.5 GB of 4x PNGs exist at a time. The `gen05` and `vtsr` paths are pure pipes. The script needs `movies-work/dl/realesrgan-ncnn/x/` (the official ncnn macOS build), `dl/models/realesr-general{,-wdn}-x4v3.pth` and `venv/` (see `movies-work/DOWNLOADS.md`).

### Installing into the game (once the player change exists)

```sh
mkdir -p ~/cat-mods/hd-movies/FMV
cp ~/cat-in-the-hat-port/movies-work/final/*.mp4 ~/cat-mods/hd-movies/FMV/
RECOMP_MODS=~/cat-mods/hd-movies tools/play.sh
```

The names must match the disc's (`FMV/intro1.mp4` replaces `D:\FMV\intro1.xmv`). This works in `recompose-tex/` now and needs patch 0009 in the main tree first; §4 has the exact steps.

### Time actually taken

All eight were made on 2026-11-24, one after another, with the GPU partly shared with the texture agent. Wall-clock times are from `final/log.tsv` and include the x265 encode.

| File | Method | Frames | Time | Size | Video / audio duration | Audio vs disc |
|---|---|---|---|---|---|---|
| VUG.mp4 | anv3 | 210 | 43 s | 2.9 MB | 7.007 / 6.973 s | bit-exact |
| magenta.mp4 | anv3 | 351 | 57 s | 2.8 MB | 11.700 / 11.666 s | bit-exact |
| Universal.mp4 | anv3 (after bwdif) | 625 | 192 s | 25.2 MB | 20.833 / 20.800 s | bit-exact |
| Win100.mp4 | anv3 | 561 | 178 s | 14.9 MB | 18.719 / 18.683 s | bit-exact |
| WinNormal.mp4 | anv3 | 751 | 137 s | 10.0 MB | 25.058 / 25.025 s | bit-exact |
| dreamworks.mp4 | gen05 | 636 | 72 s | 16.1 MB | 21.221 / 21.187 s | bit-exact |
| teaser.mp4 | gen05 (picture only) | 2789 | 214 s | 103.4 MB | 93.060 / 93.026 s | bit-exact |
| intro1.mp4 | anv3 | 2127 | 562 s | 100.6 MB | 70.971 / 70.937 s | bit-exact |
| **Total** | | **8050** | **24.3 min** | **276 MB** | | |

**Checks run on every file:**
- It decodes to the end with `ffmpeg -xerror`, with no errors.
- Its frame count equals the constant-rate slot count of the original.
- Video and audio both start at 0. The video runs about one frame (33 ms) past the last audio sample, which is the last frame's display time.
- The decoded audio's MD5 equals the original `.xmv` audio's MD5.
- Frame order: each output frame, shrunk to 80x60, matches its source frame. The mean difference is 1.5–3.7 of 255, and every file is 1.5–9 times worse when shifted by ±1 frame. So no frame is dropped, duplicated or out of order.

The results are in `final/verify.txt`. Sample frames (teaser, WinNormal, intro1) were viewed and look right. The teaser's bars are pure black, and its picture sits in place.

The x265 encode is a large part of each run. intro1 (2127 frames of swirl, 562 s) was the slowest at 0.26 s a frame. A 1440 set costs about the same again, since it is made from the same 4x frames.

**Not checked in the game:** the runtime cannot play these files until §4 is built, so in-game sync, skipping and scaling are unverified.

## 4. Player change: play `<mod>/FMV/<name>.mp4` instead of the XMV

**Status (2026-11-25): built and verified in `recompose-tex/`** (engine `build-engine`, title `titles/catinthehat/build/Release`). The runtime change is `patches/0009-xmv-replacement-player.patch`, and the title's 9-line `main.c` change is `patches/0009-title-catinthehat-main.diff`. `recompose/` (the main tree) does not have it yet; see "Main tree" below.

### What was built

- **`config/extra_symbols/56550028.json` (new).** It binds Create (0x1BD74D, 12 stack bytes), GetStreamInfo (0x1BDD75, 8), CreateAudioStream (0x1BDDE2, 20), Update (0x1BDF61, 16) and Destroy (0x1BDC91, 4).
  - `games/CatInTheHat/default_xdk_symbols.json` is regenerated with `python3 -m tools.xdk_symbols games/CatInTheHat/default.xbe`: 427 symbols became 432, the five added, none removed.
  - The title was then re-lifted `--from disasm`.
- **`src/video/media_file.{h,c}` (new).** A small FFmpeg reader that loads FFmpeg with dlopen, by major version, from the same places as `xmv_decode.c`.
  - **On macOS it decodes with VideoToolbox and has VideoToolbox convert to BGRA** (a frames context with `sw_format` BGRA, set up in `get_format`).
  - If that is refused, it falls back to VideoToolbox's own 4:2:0 output, then to FFmpeg's software decoder on 4 threads.
  - The first picture is decoded when the file opens, so an unreadable file or codec is caught while the original can still play.
  - Sound comes out as s16 at the file's own rate through swresample.
- **`src/hle/hle_xmv_play.c`.**
  - It is now portable: `xmv_fopen` / `_wfopen`, and the POSIX stubs are gone.
  - New `xmv_play_open_replacement()` looks up `<mod>/FMV/<name>.{mp4,mkv,mov,m4v}` with `xbox_mods_find`, plus a case-folded search on POSIX.
  - The title is still told the XMV header's size (640x480).
  - The replacement's pictures are timed by their own pts on the wall clock.
  - Each shown picture is copied out once (`media_render`). On the VideoToolbox BGRA path it is copied at the file's size, or halved while that still covers the window's box.
  - The picture goes to the movie layer by `d3d8_movie_set_frame_window`.
  - New log lines: `[XMV] replacement:` every 2 s, and `[XMV] replacement totals:` at close.
- **`src/hle/hle_xmv.c`.**
  - `HLE_ORIGINAL(XMVPlaybackCreate)`, and `xbox_XMVUseTitleDecoder(int)`, which `RECOMP_XMV_TITLE_DECODER=0/1` overrides.
  - In title-decoder mode, Create plays a replacement if there is one. Otherwise it runs **the game's own lifted Create**, and the other four calls follow through `XMV_OTHERS_TO_XDK`, because the object has no HLE magic.
  - So with no replacement the game's own decoder and overlay path run exactly as before.
- **`src/d3d/d3d8_movie.{c,h}` and one 3-line hunk in `src/d3d/d3d8_device.c` `present_scene`.**
  - In "window" mode the scene's movie draw only clears to black.
  - The picture is drawn at present (`d3d8_movie_present`) straight onto the swapchain, in the 4:3 box centred in the scene's fit rectangle, at the window's own pixels. The GPU does the last scale step with the existing 4-tap filter.
  - It is drawn only while the title is still showing the movie (a scene draw within 250 ms), so no stale frame survives a skip or an end.
- **Title (`titles/catinthehat/src/main.c`).** Adds "Step 5d", which calls `xbox_XMVUseTitleDecoder(1)`.

### How it differs from the draft

- **The draft played every XMV through the runtime's FFmpeg WMV2 path, even with no mod. This build keeps the game's own decoder** unless a replacement file plays (`HLE_ORIGINAL`).
  - Consequence: any title that binds `XMVPlaybackCreate` must be lifted again (`--from lift`), or it fails to link with `hle_original_XMVPlaybackCreate` undefined.
- **Scaling.** The draft handed the 2560x1920 picture to the 640x480-times-scale scene. Here the picture skips the scene, so there is no 4x supersample of the movie. It is drawn once at present at the window's pixels.
- **Colour conversion.** VideoToolbox converts to BGRA, so the CPU never converts or scales a 10-bit 4:2:0 picture. The first build did that conversion with swscale on the title's thread: 16.4 ms a picture at the user's window size (mv3).
- **Fallbacks.** A file that fails to open or decode, or whose first picture fails, falls back to the original. The draft logged and played nothing.
- **Off-Windows host decode.** `RECOMP_XMV_PLAY` keeps the runtime's own XMV decode off by default on POSIX (as before). Replacement files do not depend on it.

### Switches

| Switch | Effect |
|---|---|
| `RECOMP_MODS=<dir>` | The mod folder; a replacement lives in `<dir>/FMV/<name>.mp4`. |
| `RECOMP_XMV_REPLACE=0` | Ignore replacement files. |
| `RECOMP_MOVIE_HWDEC=0` | Use the software decoder. |
| `RECOMP_MOVIE_HWDEC=native` | Use VideoToolbox without its BGRA output. |
| `RECOMP_XMV_TITLE_DECODER=0` | Use the draft's behaviour. |
| `RECOMP_FFMPEG_DIR` | Where FFmpeg is found. Homebrew's FFmpeg is found by the built-in path. |

### Verified (runs `mv1`-`mv7`, logs in `recompose-tex/games/_pipeline/catinthehat/runs/mvN.err`, shots in `.../mvN/shots/`, sound in `movies-work/runs/mvN.wav`)

| Run | Settings | Result |
|---|---|---|
| mv1 | defaults (1280x960), `apu`, replacement | VUG, Universal and magenta played to the end. DreamWorks and intro1 skipped with START. The game reached the hub. HD frames: `mv1/shots/f033.png`; the whole route as a contact sheet is `movies-work/runs/mv1_sheet.png` (also `mv2/mv4/mv7_sheet.png`, and `vug_cmp.png`: original on the left, HD on the right). |
| mv2 | VUG.mp4 a text file, Universal missing, intro1 truncated, dreamworks and magenta present | The original VUG and Universal played (`could not be played; playing the original`, overlay path). DreamWorks and magenta were HD. The truncated intro1 played 5 pictures and ended; see the problems below. |
| mv3 | user settings (scale 4, widescreen, aniso 16, soften sharp, 2842x1720 window), first build | Played, but swscale cost 16.4 ms a picture on the title's thread, with up to 6 dropped. This led to the VideoToolbox BGRA change. |
| mv4 | user settings, final build | 0.67 ms render and 2.7 ms decode a picture; 0 or 1 dropped per movie. Bars at the sides, with the 4:3 box measured at 2293x1720 centred in the 2842x1720 window and no stretching (`mv4/shots/f002.png`). |
| mv5 | `RECOMP_XMV_REPLACE=0` with the mods present | Originals played through the game's decoder, with the original sound found in the capture. |
| mv6 | `RECOMP_AUDIO=native` | All replacement sounds found in the capture at the right places. |
| mv7 | skip through boot, front end → Play Movie Trailer | The HD teaser played. START returned to the menu with no stale frame, and the sound stopped (`mv7/shots/f027.png`-`f036.png`). |

- **Speed.** Every movie showed one picture per 33.4 ms on the wall clock. VUG closed after 209 pictures (7.0 s), Universal after 625 (20.8 s) and magenta after 351 (11.7 s), which are the files' own lengths.
- **Sound** (`movies-work/tools/av_locate.py`, cross-correlating each file's sound with the capture):
  - every movie's sound is present and continuous at the right speed;
  - over 20 s windows it holds to 0 ms, with occasional single steps of 5-20 ms;
  - after a skip, the movie's sound is gone (correlation below 0.15).
- **A/V offset.** The poll lines compare the picture clock with the movie voice's played position. The sound trails the picture by 4-35 ms for the length of each movie, with no accumulation. That is within lip-sync tolerance.

### Decode cost (Apple M5 Pro, 2560x1920 HEVC Main10, in game)

| | decode (wall, title thread) | copy-out | CPU per picture |
|---|---|---|---|
| VideoToolbox to BGRA, user window (2293x1720 box) | 2.7 ms | 0.67 ms (copy at 2560x1920; GPU scales 0.9x) | ~0.9 ms |
| same, 1280x960 window | 2.7 ms | 2.7 ms (2x2 average to 1280x960, drawn 1:1) | ~3 ms |
| VideoToolbox native + swscale (first build) | 1.5 ms | 4.2 ms at 1280x960, 16.4 ms at 2293x1720 | |
| software decoder (`RECOMP_MOVIE_HWDEC=0`, bench only) | ~29 ms CPU on 4 threads | 14 ms | ~29 ms |

- Decoding is hardware. Pictures are dropped only at the very start of a movie (at most 1).
- **The 2560x1920 set is recommended.** It costs about 1 ms of CPU a picture, and at the user's window it is drawn from more pixels than the box has. The 1920x1440 set would be enlarged 1.19x there, and it was not made.

### Not verified, and known problems

- **Truncated or damaged files.** One that decodes its first picture but breaks later ends the movie early. The game then continues; it does not fall back to the original part-way.
- **Not reached:** Win100 and WinNormal (end of game), full-length intro1 (skipped at 16 s in each run), fullscreen, windows smaller than 960 px tall (2x or 4x reduction; a 4x reduction costs ~9 ms), and Windows or Linux builds.
- **Frame interpolation.** Not tested: the user's `frame_interp` is 1, which is off.
- **Main tree:**
  - The `d3d8_device.c` hunk does not apply to `recompose/`, because the post-processing work changed the resolve line. The three added lines go right after the `d3d8_display_resolve(...)` call in `present_scene`.
  - The main tree also needs the title `main.c` diff, the `xdk_symbols` regeneration, a `--from disasm` re-lift, and the engine and title rebuilt.

### Install, for the user's play setup (after the main tree has the change)

```sh
mkdir -p ~/cat-in-the-hat-port/hd-movies/FMV
cp -c ~/cat-in-the-hat-port/movies-work/final/*.mp4 ~/cat-in-the-hat-port/hd-movies/FMV/
RECOMP_MODS=~/cat-in-the-hat-port/hd-movies tools/play.sh
```

- The names are the disc's, so `FMV/intro1.mp4` replaces `D:\FMV\intro1.xmv` (case does not matter).
- Leaving `RECOMP_MODS` unset, or setting `RECOMP_XMV_REPLACE=0`, plays the originals.
- FFmpeg comes from Homebrew (`/opt/homebrew/lib`, avcodec 63).

## 5. Where the user's Adobe tools beat the free route

- **After Effects**: hand repair that no upscaler does.
  - Rebuild the Universal "© 1997" line and the VUG and Magenta logos as clean vector or 3D layers over the upscale, when the user has the art; for logos, a rebuild is better than any upscale.
  - Use Detail-preserving Upscale with frame blending off for the flat logos.
  - Use mask tracking to sharpen only the faces in the teaser.
  - Remove the teaser's letterbox noise, and re-time Universal's interlaced fields better than bwdif where it combs: the Twixtor-style field tools, or Interpret Footage → Separate Fields.
- **Premiere Pro**:
  - Assemble and colour-check the eight files: Lumetri, BT.709 scopes, and confirming the 601-to-709 conversion did not shift reds and blues.
  - Its AI "Enhance Speech" does not apply here. Its newer generative or AI upscaling, if the installed version has it, would be a fourth candidate to compare on the live-action teaser. It is cloud-assisted in some versions, though, and the rules here allow **local processing only**, so check that before using it on game files.
- **Media Encoder**: hardware HEVC/ProRes encoding with presets, and batch renders from AE or Premiere. Its output is not better than x265 at crf 16; it is easier to manage.
- **The free route is enough** for the CG movies. Where Adobe could beat the free route is hand work on the three logos and the live-action teaser.

## Appendix: the first draft diff (superseded by §4 and `patches/0009-xmv-replacement-player.patch`)

```diff
UNBUILT AND UNTESTED. Draft only: written against recompose at the state of
2026-11-24 without compiling it. Paths are relative to recompose/.

--- /dev/null
+++ b/config/extra_symbols/56550028.json
@@ -0,0 +1,62 @@
+{
+  "_title": "Dr. Seuss' The Cat in the Hat (0x56550028), XDK 5659",
+  "_why": [
+    "XbSymbolDatabase does not cover XMV. scripts/section_calls.py finds five",
+    "calls crossing into the XMV section (0x001BD640..0x001E5374), all from the",
+    "title's movie player at 0x000F6640. Create, Destroy and GetStreamInfo sit",
+    "at +0x10D, +0x651 and +0x735 into the section, the offsets Black, Future",
+    "Perfect and Breakdown have. The player calls them in the XDK 5659 order",
+    "(XMVDecoder_CreateDecoderForFile, _GetVideoDescriptor, _EnableAudioStream,",
+    "_GetNextFrame, _CloseDecoder); the toolkit's names are used. There is no",
+    "Start: playback starts at the first Update, which hle_xmv.c allows for."
+  ],
+  "symbols": [
+    {
+      "library": "XMV", "kind": "function", "address": 1824589,
+      "name": "XMVPlaybackCreate", "call": "stdcall", "stack_bytes": 12,
+      "_note": "0x001BD74D, from 0x000F665A: (0, path from the player's first argument, &handle at [ebp-0x4C]). A zero handle makes the player skip the movie; it is not fatal."
+    },
+    {
+      "library": "XMV", "kind": "function", "address": 1826165,
+      "name": "XMVPlaybackGetStreamInfo", "call": "stdcall", "stack_bytes": 8,
+      "_note": "0x001BDD75, from 0x000F6678: (handle, &desc). Reads width +0 and height +4 (they size the YUY2 texture it creates through D3DDevice_CreateTexture2) and the audio stream count +0xC."
+    },
+    {
+      "library": "XMV", "kind": "function", "address": 1826274,
+      "name": "XMVPlaybackCreateAudioStream", "call": "stdcall", "stack_bytes": 20,
+      "_note": "0x001BDDE2, from 0x000F6695, only when the audio stream count is non-zero: (handle, 0, 0, 0, NULL). The output slot is NULL: the XDK plays the sound itself."
+    },
+    {
+      "library": "XMV", "kind": "function", "address": 1826657,
+      "name": "XMVPlaybackUpdate", "call": "stdcall", "stack_bytes": 16,
+      "_note": "0x001BDF61, from 0x000F68B1, once per loop (each loop waits for a vblank and calls UpdateOverlay): (handle, the YUY2 texture's level-0 surface, &status, 0). Leaves the loop on status 2 or 3, or on a skip press."
+    },
+    {
+      "library": "XMV", "kind": "function", "address": 1825937,
+      "name": "XMVPlaybackDestroy", "call": "stdcall", "stack_bytes": 4,
+      "_note": "0x001BDC91, from 0x000F66E6, 0x000F6735, 0x000F680F and 0x000F698D (error paths and the normal end), with the handle."
+    }
+  ]
+}

--- a/src/video/CMakeLists.txt
+++ b/src/video/CMakeLists.txt
@@ add_library(xbox_video STATIC
     xmv_demux.c
     xmv_decode.c
+    media_file.c
 )

--- /dev/null
+++ b/src/video/media_file.h
@@ -0,0 +1,40 @@
+/*
+ * media_file.h -- a replacement movie in any container and codec FFmpeg
+ * reads (an upscaled MP4/MKV/MOV standing in for an XMV), decoded to BGRA
+ * at the file's own size and s16 PCM at the file's own rate.
+ *
+ * FFmpeg's libavformat, libavcodec, libavutil, libswscale and libswresample
+ * are loaded at run time from the same places xmv_decode.c looks (beside the
+ * executable, RECOMP_FFMPEG_DIR, XMV_FFMPEG_BIN). Without them media_open
+ * returns NULL and the caller plays the XMV as before.
+ */
+#ifndef XBOXRECOMP_MEDIA_FILE_H
+#define XBOXRECOMP_MEDIA_FILE_H
+
+#include <stdint.h>
+
+typedef struct media_file media_file;
+
+typedef struct media_info {
+    uint32_t width, height;          /* the picture as stored (square pixels assumed) */
+    uint32_t duration_ms;            /* container duration, 0 if unknown */
+    int      has_audio;
+    uint32_t rate, channels;         /* what media_next_audio hands out: s16, 1 or 2 ch */
+} media_info;
+
+media_file *media_open(const char *host_path, media_info *info);
+
+/* The next picture: 1 with *bgra (width*height*4, top row first, owned by
+ * the file, valid until the next call) and its time in ms from the stream's
+ * own timestamps, measured from the first picture; 0 at the end; -1 on an
+ * error. Sound read on the way is queued for media_next_audio. */
+int media_next_video(media_file *m, const uint8_t **bgra, uint32_t *pts_ms);
+
+/* All sound queued since the last call, s16 interleaved: 1 with data (valid
+ * until the next call), 0 when there is none. */
+int media_next_audio(media_file *m, const uint8_t **pcm, uint32_t *bytes);
+
+void media_close(media_file *m);
+
+#endif

--- /dev/null
+++ b/src/video/media_file.c
@@ -0,0 +1,330 @@
+/*
+ * media_file.c -- see media_file.h. Loaded like xmv_decode.c: by the major
+ * versions the headers name, so struct layouts match the libraries.
+ */
+#include "media_file.h"
+
+#include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
+
+#if defined(XMV_HAVE_FFMPEG)
+
+#include <libavformat/avformat.h>
+#include <libavcodec/avcodec.h>
+#include <libavutil/channel_layout.h>
+#include <libavutil/frame.h>
+#include <libswscale/swscale.h>
+#include <libswresample/swresample.h>
+
+#if defined(_WIN32)
+#include <windows.h>
+typedef HMODULE lib_t;
+static lib_t lib_open(const char *dir, const char *name)
+{
+    char path[MAX_PATH * 2];
+    if (!dir) return LoadLibraryA(name);
+    snprintf(path, sizeof path, "%s\\%s", dir, name);
+    return LoadLibraryExA(path, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
+}
+static void *lib_sym(lib_t l, const char *s) { return (void *)GetProcAddress(l, s); }
+#define LIBNAME(base, major) base "-" STR(major) ".dll"
+#else
+#include <dlfcn.h>
+typedef void *lib_t;
+static lib_t lib_open(const char *dir, const char *name)
+{
+    char path[4096];
+    if (!dir) return dlopen(name, RTLD_NOW | RTLD_GLOBAL);
+    snprintf(path, sizeof path, "%s/%s", dir, name);
+    return dlopen(path, RTLD_NOW | RTLD_GLOBAL);
+}
+static void *lib_sym(lib_t l, const char *s) { return dlsym(l, s); }
+#if defined(__APPLE__)
+#define LIBNAME(base, major) "lib" base "." STR(major) ".dylib"
+#else
+#define LIBNAME(base, major) "lib" base ".so." STR(major)
+#endif
+#endif
+#define STR2(x) #x
+#define STR(x) STR2(x)
+
+static struct {
+    int tried, ok;
+    int (*open_input)(AVFormatContext **, const char *, const AVInputFormat *, AVDictionary **);
+    int (*find_stream_info)(AVFormatContext *, AVDictionary **);
+    int (*find_best_stream)(AVFormatContext *, enum AVMediaType, int, int, const AVCodec **, int);
+    int (*read_frame)(AVFormatContext *, AVPacket *);
+    void (*close_input)(AVFormatContext **);
+    AVCodecContext *(*alloc_context3)(const AVCodec *);
+    int (*parameters_to_context)(AVCodecContext *, const AVCodecParameters *);
+    int (*open2)(AVCodecContext *, const AVCodec *, AVDictionary **);
+    void (*free_context)(AVCodecContext **);
+    int (*send_packet)(AVCodecContext *, const AVPacket *);
+    int (*receive_frame)(AVCodecContext *, AVFrame *);
+    AVPacket *(*packet_alloc)(void);
+    void (*packet_free)(AVPacket **);
+    void (*packet_unref)(AVPacket *);
+    AVFrame *(*frame_alloc)(void);
+    void (*frame_free)(AVFrame **);
+    struct SwsContext *(*sws_get)(int, int, enum AVPixelFormat, int, int, enum AVPixelFormat,
+                                  int, SwsFilter *, SwsFilter *, const double *);
+    int (*sws_scale)(struct SwsContext *, const uint8_t *const[], const int[], int, int,
+                     uint8_t *const[], const int[]);
+    int (*sws_colorspace)(struct SwsContext *, const int[4], int, const int[4], int, int, int, int);
+    const int *(*sws_coeffs)(int);
+    void (*sws_free)(struct SwsContext *);
+    int (*swr_alloc2)(struct SwrContext **, const AVChannelLayout *, enum AVSampleFormat, int,
+                      const AVChannelLayout *, enum AVSampleFormat, int, int, void *);
+    int (*swr_init)(struct SwrContext *);
+    int (*swr_convert)(struct SwrContext *, uint8_t *const *, int, const uint8_t *const *, int);
+    void (*swr_free)(struct SwrContext **);
+    void (*ch_layout_default)(AVChannelLayout *, int);
+} ff;
+
+static int ff_load(void)
+{
+    const char *dirs[4];
+    lib_t fmt = NULL, codec = NULL, util = NULL, sws = NULL, swr = NULL;
+    int i;
+
+    if (ff.tried) return ff.ok;
+    ff.tried = 1;
+    dirs[0] = NULL;
+    dirs[1] = getenv("RECOMP_FFMPEG_DIR");
+#ifdef XMV_FFMPEG_BIN
+    dirs[2] = XMV_FFMPEG_BIN;
+#else
+    dirs[2] = NULL;
+#endif
+#if defined(__APPLE__)
+    dirs[3] = "@executable_path";
+#else
+    dirs[3] = NULL;
+#endif
+    for (i = 0; i < 4 && !fmt; i++) {
+        if (i > 0 && !dirs[i]) continue;
+        if (!(util = lib_open(dirs[i], LIBNAME("avutil", LIBAVUTIL_VERSION_MAJOR)))) continue;
+        swr   = lib_open(dirs[i], LIBNAME("swresample", LIBSWRESAMPLE_VERSION_MAJOR));
+        sws   = lib_open(dirs[i], LIBNAME("swscale", LIBSWSCALE_VERSION_MAJOR));
+        codec = lib_open(dirs[i], LIBNAME("avcodec", LIBAVCODEC_VERSION_MAJOR));
+        fmt   = lib_open(dirs[i], LIBNAME("avformat", LIBAVFORMAT_VERSION_MAJOR));
+    }
+    if (!fmt || !codec || !util || !sws || !swr) {
+        fprintf(stderr, "[MOVIE] FFmpeg's avformat/swscale/swresample not found: "
+                        "replacement movies are not played\n");
+        return 0;
+    }
+#define LOAD(field, lib, name) \
+    if (!(*(void **)&ff.field = lib_sym(lib, name))) { \
+        fprintf(stderr, "[MOVIE] FFmpeg is missing %s\n", name); return 0; }
+    LOAD(open_input, fmt, "avformat_open_input");
+    LOAD(find_stream_info, fmt, "avformat_find_stream_info");
+    LOAD(find_best_stream, fmt, "av_find_best_stream");
+    LOAD(read_frame, fmt, "av_read_frame");
+    LOAD(close_input, fmt, "avformat_close_input");
+    LOAD(alloc_context3, codec, "avcodec_alloc_context3");
+    LOAD(parameters_to_context, codec, "avcodec_parameters_to_context");
+    LOAD(open2, codec, "avcodec_open2");
+    LOAD(free_context, codec, "avcodec_free_context");
+    LOAD(send_packet, codec, "avcodec_send_packet");
+    LOAD(receive_frame, codec, "avcodec_receive_frame");
+    LOAD(packet_alloc, codec, "av_packet_alloc");
+    LOAD(packet_free, codec, "av_packet_free");
+    LOAD(packet_unref, codec, "av_packet_unref");
+    LOAD(frame_alloc, util, "av_frame_alloc");
+    LOAD(frame_free, util, "av_frame_free");
+    LOAD(ch_layout_default, util, "av_channel_layout_default");
+    LOAD(sws_get, sws, "sws_getContext");
+    LOAD(sws_scale, sws, "sws_scale");
+    LOAD(sws_colorspace, sws, "sws_setColorspaceDetails");
+    LOAD(sws_coeffs, sws, "sws_getCoefficients");
+    LOAD(sws_free, sws, "sws_freeContext");
+    LOAD(swr_alloc2, swr, "swr_alloc_set_opts2");
+    LOAD(swr_init, swr, "swr_init");
+    LOAD(swr_convert, swr, "swr_convert");
+    LOAD(swr_free, swr, "swr_free");
+#undef LOAD
+    ff.ok = 1;
+    return 1;
+}
+
+struct media_file {
+    AVFormatContext *fmt;
+    AVCodecContext  *vdec, *adec;
+    int              vidx, aidx;
+    AVPacket        *pkt;
+    AVFrame         *frame;
+    struct SwsContext *sws;
+    struct SwrContext *swr;
+    media_info       info;
+    uint8_t         *bgra;
+    int64_t          first_pts;      /* AV_NOPTS_VALUE until the first picture */
+    uint8_t         *pcm, *pcm_out;  /* queued sound, and the block last handed out */
+    uint32_t         pcm_len, pcm_cap, pcm_out_cap;
+    int              eof;
+};
+
+static AVCodecContext *open_decoder(AVFormatContext *fmt, int idx)
+{
+    const AVCodec *c = NULL;
+    AVCodecContext *ctx;
+    enum AVMediaType t = fmt->streams[idx]->codecpar->codec_type;
+    if (ff.find_best_stream(fmt, t, idx, -1, &c, 0) != idx || !c) return NULL;
+    if (!(ctx = ff.alloc_context3(c))) return NULL;
+    if (ff.parameters_to_context(ctx, fmt->streams[idx]->codecpar) < 0 ||
+        ff.open2(ctx, c, NULL) < 0) {
+        ff.free_context(&ctx);
+        return NULL;
+    }
+    return ctx;
+}
+
+media_file *media_open(const char *host_path, media_info *info)
+{
+    media_file *m;
+    if (!ff_load()) return NULL;
+    if (!(m = (media_file *)calloc(1, sizeof *m))) return NULL;
+    m->first_pts = AV_NOPTS_VALUE;
+    if (ff.open_input(&m->fmt, host_path, NULL, NULL) < 0 ||
+        ff.find_stream_info(m->fmt, NULL) < 0) goto fail;
+    m->vidx = ff.find_best_stream(m->fmt, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0);
+    if (m->vidx < 0 || !(m->vdec = open_decoder(m->fmt, m->vidx))) goto fail;
+    m->aidx = ff.find_best_stream(m->fmt, AVMEDIA_TYPE_AUDIO, -1, m->vidx, NULL, 0);
+    if (m->aidx >= 0) m->adec = open_decoder(m->fmt, m->aidx);
+    m->info.width  = (uint32_t)m->vdec->width;
+    m->info.height = (uint32_t)m->vdec->height;
+    m->info.duration_ms = m->fmt->duration > 0 ? (uint32_t)(m->fmt->duration / 1000) : 0;
+    if (m->adec) {
+        AVChannelLayout out;
+        int ch = m->adec->ch_layout.nb_channels >= 2 ? 2 : 1;
+        ff.ch_layout_default(&out, ch);
+        if (ff.swr_alloc2(&m->swr, &out, AV_SAMPLE_FMT_S16, m->adec->sample_rate,
+                          &m->adec->ch_layout, m->adec->sample_fmt, m->adec->sample_rate,
+                          0, NULL) >= 0 && ff.swr_init(m->swr) >= 0) {
+            m->info.has_audio = 1;
+            m->info.rate = (uint32_t)m->adec->sample_rate;
+            m->info.channels = (uint32_t)ch;
+        }
+    }
+    /* Pictures to BGRA at their own size. The matrix and range are the
+     * file's (an HD file is tagged BT.709); untagged, by its height, as
+     * players do. Not hard-wired BT.601 like xmv_decode.c's. */
+    m->sws = ff.sws_get(m->vdec->width, m->vdec->height, m->vdec->pix_fmt,
+                        m->vdec->width, m->vdec->height, AV_PIX_FMT_BGRA,
+                        SWS_POINT, NULL, NULL, NULL);
+    if (!m->sws) goto fail;
+    {
+        int cs = m->vdec->colorspace;
+        int full = m->vdec->color_range == AVCOL_RANGE_JPEG;
+        if (cs == AVCOL_SPC_UNSPECIFIED)
+            cs = m->vdec->height > 576 ? AVCOL_SPC_BT709 : AVCOL_SPC_SMPTE170M;
+        ff.sws_colorspace(m->sws, ff.sws_coeffs(cs), full, ff.sws_coeffs(AVCOL_SPC_BT709), 1,
+                          0, 1 << 16, 1 << 16);
+    }
+    m->bgra = (uint8_t *)malloc((size_t)m->info.width * m->info.height * 4u);
+    m->pkt = ff.packet_alloc();
+    m->frame = ff.frame_alloc();
+    if (!m->bgra || !m->pkt || !m->frame) goto fail;
+    if (info) *info = m->info;
+    return m;
+fail:
+    media_close(m);
+    return NULL;
+}
+
+static void queue_audio(media_file *m, const AVFrame *f)
+{
+    uint32_t frame_bytes = m->info.channels * 2u;
+    int max_out = f->nb_samples + 256;
+    uint8_t *dst;
+    int got;
+    if (m->pcm_len + (uint32_t)max_out * frame_bytes > m->pcm_cap) {
+        uint32_t cap = (m->pcm_len + (uint32_t)max_out * frame_bytes) * 2u;
+        uint8_t *q = (uint8_t *)realloc(m->pcm, cap);
+        if (!q) return;
+        m->pcm = q;
+        m->pcm_cap = cap;
+    }
+    dst = m->pcm + m->pcm_len;
+    got = ff.swr_convert(m->swr, &dst, max_out, (const uint8_t *const *)f->extended_data, f->nb_samples);
+    if (got > 0) m->pcm_len += (uint32_t)got * frame_bytes;
+}
+
+int media_next_video(media_file *m, const uint8_t **bgra, uint32_t *pts_ms)
+{
+    for (;;) {
+        int r = ff.receive_frame(m->vdec, m->frame);
+        if (r == 0) {
+            AVRational tb = m->fmt->streams[m->vidx]->time_base;
+            int64_t pts = m->frame->best_effort_timestamp;
+            uint8_t *dst[4] = { m->bgra, NULL, NULL, NULL };
+            int dst_stride[4] = { (int)m->info.width * 4, 0, 0, 0 };
+            if (pts == AV_NOPTS_VALUE) pts = m->first_pts == AV_NOPTS_VALUE ? 0 : m->first_pts;
+            if (m->first_pts == AV_NOPTS_VALUE) m->first_pts = pts;
+            *pts_ms = (uint32_t)((pts - m->first_pts) * 1000 * tb.num / tb.den);
+            ff.sws_scale(m->sws, (const uint8_t *const *)m->frame->data, m->frame->linesize,
+                         0, m->frame->height, dst, dst_stride);
+            *bgra = m->bgra;
+            return 1;
+        }
+        if (r != AVERROR(EAGAIN)) return 0;            /* AVERROR_EOF: drained */
+        if (m->eof) return 0;
+        if (ff.read_frame(m->fmt, m->pkt) < 0) {
+            m->eof = 1;
+            ff.send_packet(m->vdec, NULL);              /* drain the last pictures */
+            continue;
+        }
+        if (m->pkt->stream_index == m->vidx) {
+            ff.send_packet(m->vdec, m->pkt);
+        } else if (m->adec && m->info.has_audio && m->pkt->stream_index == m->aidx &&
+                   ff.send_packet(m->adec, m->pkt) >= 0) {
+            while (ff.receive_frame(m->adec, m->frame) == 0) queue_audio(m, m->frame);
+        }
+        ff.packet_unref(m->pkt);
+    }
+}
+
+int media_next_audio(media_file *m, const uint8_t **pcm, uint32_t *bytes)
+{
+    uint8_t *t;
+    uint32_t c;
+    if (!m->pcm_len) return 0;
+    /* Hand out the queue and start a new one in the other buffer, so the
+     * block handed out stays valid until the next call. */
+    t = m->pcm_out;      c = m->pcm_out_cap;
+    m->pcm_out = m->pcm; m->pcm_out_cap = m->pcm_cap;
+    *pcm = m->pcm_out;
+    *bytes = m->pcm_len;
+    m->pcm = t;          m->pcm_cap = c;
+    m->pcm_len = 0;
+    return 1;
+}
+
+void media_close(media_file *m)
+{
+    if (!m) return;
+    if (m->sws) ff.sws_free(m->sws);
+    if (m->swr) ff.swr_free(&m->swr);
+    if (m->vdec) ff.free_context(&m->vdec);
+    if (m->adec) ff.free_context(&m->adec);
+    if (m->fmt) ff.close_input(&m->fmt);
+    if (m->pkt) ff.packet_free(&m->pkt);
+    if (m->frame) ff.frame_free(&m->frame);
+    free(m->bgra);
+    free(m->pcm);
+    free(m->pcm_out);
+    free(m);
+}
+
+#else  /* built without FFmpeg's headers */
+
+media_file *media_open(const char *p, media_info *i) { (void)p; (void)i; return NULL; }
+int media_next_video(media_file *m, const uint8_t **b, uint32_t *t) { (void)m; (void)b; (void)t; return -1; }
+int media_next_audio(media_file *m, const uint8_t **p, uint32_t *n) { (void)m; (void)p; (void)n; return 0; }
+void media_close(media_file *m) { (void)m; }
+
+#endif

--- a/src/hle/hle_xmv_play.c
+++ b/src/hle/hle_xmv_play.c
@@ -16,26 +16,40 @@
 #include "hle_xmv_play.h"

 #include <stdio.h>
 #include <stdlib.h>
 #include <string.h>

+#include "platform/xbox_winnt.h"           /* QueryPerformanceCounter etc. on POSIX too */
 #include "hle.h"
 #include "../kernel/xbox_memory_layout.h"   /* xbox_EnvSwitch */

-#if defined(_WIN32)
-#include <windows.h>
-
+/* The host player was Windows-only. Everything it needs exists on macOS and
+ * Linux through platform/win32_compat (QueryPerformanceCounter) and
+ * audio_output_sdl.c (RECOMP_AUDIO_SLOT_MOVIE); only the file open differs. */
 #include "audio_output.h"
 #include "xbox_adpcm.h"
 #include "xmv_demux.h"
 #include "xmv_decode.h"
+#include "media_file.h"
 #include "d3d8_movie.h"

 void hle_d3d8_movie_surface(uint32_t data, uint32_t xbox_format);

-/* kernel_path.c: an Xbox path to the host file it names. */
-BOOL xbox_translate_path(const char *xbox_path, WCHAR *host_path_buf, DWORD buf_size);
+/* kernel_path.c / kernel.h, declared here as other hle files do. */
+#if defined(_WIN32)
+typedef WCHAR xmv_host_char;
+#define xmv_fopen(p) _wfopen((p), L"rb")
+#else
+typedef char xmv_host_char;
+#define xmv_fopen(p) fopen((p), "rb")
+#endif
+BOOL xbox_translate_path(const char *xbox_path, xmv_host_char *host_path_buf, DWORD buf_size);
+int  xbox_mods_find(const char *rel, char *out, size_t n);

 #define MAX_MOVIES      4
 #define MAX_CATCH_UP    8u          /* pictures decoded in one poll when behind */
 #define AUDIO_CHUNK     8192u       /* bytes per submission */

 typedef struct {
     int      used;
     xmv_demux dm;
     xmv_video_decoder *dec;
+    media_file *rep;                /* a replacement file playing instead, or NULL */
+    const uint8_t *rep_bgra;        /* its next picture, owned by rep */
     uint8_t *bgra;
     uint32_t w, h;
@@ static void take_audio(movie *m)
 {
     const uint8_t *a;
     uint32_t n;

+    if (m->rep) {                   /* already PCM, at the file's rate */
+        if (m->audio && media_next_audio(m->rep, &a, &n))
+            append_pcm(m, a, n);
+        return;
+    }
     if (!m->audio || !xmv_next_audio(&m->dm, 0, &a, &n))
         return;
@@ int xmv_play_open(uint32_t source_va, uint32_t *width, uint32_t *height)
 {
     char path[300];
-    WCHAR host[MAX_PATH * 2];
+    xmv_host_char host[MAX_PATH * 2];
     FILE *f;
     movie *m = NULL;
     int i;
@@
-    if (!xbox_translate_path(path, host, MAX_PATH * 2) || !(f = _wfopen(host, L"rb"))) {
+    if (!xbox_translate_path(path, host, MAX_PATH * 2) || !(f = xmv_fopen(host))) {
         fprintf(stderr, "[XMV] %s: not found on the host; the movie is skipped\n", path);
         return 0;
     }
     memset(m, 0, sizeof *m);
     if (xmv_open_file(&m->dm, f) != 0) {
         fprintf(stderr, "[XMV] %s: not an XMV file this reads; the movie is skipped\n", path);
         return 0;
     }
+    /* The title is always told the XMV's own size (GetStreamInfo): it sizes
+     * the surface it creates from it -- The Cat in the Hat makes a YUY2
+     * texture of exactly that size -- so a 2560x1920 replacement must not
+     * leak into the title. The replacement's own size goes only to the
+     * movie layer, which draws it at 4:3 over the frame. */
+    *width = m->dm.width;
+    *height = m->dm.height;
+    if (open_replacement(m, path)) {
+        m->used = 1;
+        if (!g_qpf.QuadPart)
+            QueryPerformanceFrequency(&g_qpf);
+        return (int)(m - g_movies) + 1;
+    }
     m->dec = xmv_decoder_create(m->dm.width, m->dm.height, m->dm.extradata);
@@
     m->used = 1;
-    *width = m->w;
-    *height = m->h;
     fprintf(stderr, "[XMV] playing %s: %ux%u, %s\n", path, m->w, m->h,
@@
+/* RECOMP_MODS: <mod>/FMV/<name>.mp4 (or .mkv, .mov, .m4v) for a title path
+ * ending in FMV\<name>.xmv -- the folder and the name the disc uses, any
+ * container and codec FFmpeg reads. RECOMP_XMV_REPLACE=0 ignores them.
+ * The XMV stays open: its header gave the title its size, and nothing else
+ * is read from it. */
+static int open_replacement(movie *m, const char *xbox_path)
+{
+    static const char *const exts[] = { "mp4", "mkv", "mov", "m4v" };
+    const char *base = strrchr(xbox_path, '\\');
+    char name[128], rel[192], host[1024];
+    media_info info;
+    size_t n;
+    unsigned i;
+
+    if (!xbox_EnvSwitch("RECOMP_XMV_REPLACE", 1))
+        return 0;
+    base = base ? base + 1 : xbox_path;
+    n = strlen(base);
+    if (n < 5 || n - 4 >= sizeof name)
+        return 0;
+    memcpy(name, base, n - 4);                   /* drop ".xmv" */
+    name[n - 4] = '\0';
+    for (i = 0; i < sizeof exts / sizeof exts[0]; i++) {
+        snprintf(rel, sizeof rel, "FMV/%s.%s", name, exts[i]);
+        if (xbox_mods_find(rel, host, sizeof host) >= 0)
+            break;
+    }
+    if (i == sizeof exts / sizeof exts[0])
+        return 0;
+    if (!(m->rep = media_open(host, &info))) {
+        fprintf(stderr, "[XMV] %s: replacement %s could not be opened; playing the XMV\n",
+                xbox_path, host);
+        return 0;
+    }
+    m->w = info.width;
+    m->h = info.height;
+    m->bgra = (uint8_t *)calloc((size_t)m->w * m->h, 4);
+    if (!m->bgra) {
+        media_close(m->rep);
+        m->rep = NULL;
+        return 0;
+    }
+    m->audio = info.has_audio;
+    m->rate = info.rate;
+    m->channels = info.channels;
+    m->codec = 0x0001u;                          /* PCM from here on */
+    fprintf(stderr, "[XMV] playing %s from replacement %s: %ux%u, %u ms, %s\n", xbox_path,
+            host, info.width, info.height, info.duration_ms,
+            info.has_audio ? "its own sound" : "no sound");
+    fflush(stderr);
+    return 1;
+}
@@ static int read_next(movie *m)
     if (m->have_next || m->video_done)
         return m->have_next;
+    if (m->rep) {
+        /* Decoded here rather than when due: the picture is already BGRA at
+         * the file's size, and media_next_video reads its packets' sound. */
+        r = media_next_video(m->rep, &m->rep_bgra, &m->next_pts);
+        take_audio(m);
+        if (r != 1) {
+            m->video_done = 1;
+            return 0;
+        }
+        m->have_next = 1;
+        return 1;
+    }
     r = xmv_next_video(&m->dm, &p, &n, &pts, &key);
@@ uint32_t xmv_play_update(int handle, uint32_t surface_va, uint32_t *pts_ms)
     while (read_next(m) && m->next_pts <= now && decoded < MAX_CATCH_UP) {
-        if (xmv_decoder_decode(m->dec, m->next, m->next_size, m->next_pts, m->bgra) == 1) {
+        if (m->rep) {
+            /* Copied out now: the loop's next read_next decodes the
+             * following picture into the same buffer, due or not. */
+            memcpy(m->bgra, m->rep_bgra, (size_t)m->w * m->h * 4u);
+            got = 1;
+            shown_pts = m->next_pts;
+        } else if (xmv_decoder_decode(m->dec, m->next, m->next_size, m->next_pts, m->bgra) == 1) {
             got = 1;
             shown_pts = m->next_pts;
         }
         m->have_next = 0;
         decoded++;
     }
     feed_audio(m);
     if (got) {
         if (pts_ms)
             *pts_ms = shown_pts;
         write_surface(m, surface_va);            /* already scales m->w x m->h down to the
                                                     title's surface, nearest neighbour */
         d3d8_movie_set_frame(m->bgra, m->w, m->h);   /* full size on the movie layer */
         m->shown++;
         return 1u;
     }
@@ void xmv_play_close(int handle)
     d3d8_movie_clear();
-    xmv_decoder_destroy(m->dec);
+    media_close(m->rep);
+    xmv_decoder_destroy(m->dec);
     xmv_close(&m->dm);
@@
-#else  /* !_WIN32: no host player yet */
-... the five stubs ...
-#endif

NOTE on the draft: read_next() decodes the next picture as soon as the
previous one is consumed, into media_file's single BGRA buffer, so the due
picture is copied to m->bgra before the loop reads on (about 20 MB per shown
picture at 2560x1920: cheap next to the upload). With MAX_CATCH_UP > 1 a
skipped picture is still colour-converted; keeping the AVFrame and running
sws_scale only for the picture shown is the obvious refinement.
```
