# Offline AI upscaling for the HD pack

Everything runs on this Mac and nothing else. No game image or derived image has been
uploaded anywhere, and no online upscaler or API was used. The tools are in `tools/upscale/`,
the outputs are in `hd-pack/`, and downloads with their checksums are listed in
`tools/upscale/DOWNLOADS.md`.

## Engine

The engine is PyTorch with the MPS (Metal) backend plus **spandrel**, which is the
model-loading library inside chaiNNer. It lives in a private venv at `tools/upscale/.venv`
(816 MB). The ten models are 1.7 GB on disk after conversion; about 0.87 GB was downloaded.

Why this engine and not the alternatives:

- **chaiNNer** itself is a GUI node editor, so batch runs need a GUI step. spandrel is the
  same loader, so every OpenModelDB model that chaiNNer can run, this setup can run from the
  shell.
- **ncnn-vulkan** builds (realesrgan-ncnn-vulkan, upscayl-bin) run through MoltenVK on macOS.
  They only take ESRGAN/Compact-style models converted to ncnn, and they cannot run the
  transformer models (DAT, RGT) that the best texture models use.
- **ONNX Runtime + CoreML**: only some models ship as ONNX, and transformer models fall back
  to the CPU.
- PyTorch MPS runs all ten candidates (ESRGAN, DAT2, RGT, RealPLKSR) natively on the GPU in
  fp32. Re-running gives byte-identical PNGs: this was checked by running the same image twice
  and comparing the files (see "Determinism" below).

Safety: model weights are loaded only from `.safetensors`. Models published as pickled `.pth`
were converted once by `convert_model.py`, using `torch.load(weights_only=True)` in an
isolated `python -I` process. Every download was checked against the sha256 recorded in
OpenModelDB's metadata repository.

## Tools

| File | What it does |
|---|---|
| `fetch_models.sh` + `models.tsv` | Downloads each model from its official URL (https only), checks the sha256 and converts it to `.safetensors`. |
| `convert_model.py` | Converts .pth to .safetensors with `weights_only=True`. Called by fetch_models.sh. |
| `upscale.py` | The batch upscaler (see below). |
| `sheet.py` | Contact sheets: overview with the crop marked, original (nearest), Lanczos and one panel per model, labelled. Alpha is drawn over a checkerboard. For tileable inputs the first crop sits across the wrap corner, so a seam would show in the middle of the panel. |
| `extract_r24.py` | Decodes every `.R24` in the game's `.wad/.inf` archives into upright RGB PNGs. |
| `make_testset.py` | Builds the R24, `Textures/` and synthetic palettised bake-off inputs. |
| `classify.py` | Sorts dumped textures into upscaling classes (below). Writes a CSV. |
| `bakeoff.sh` | Runs each model over the bake-off sets, one model at a time, and logs timing. |
| `r24_pack.py` | Upscales all R24 images to `hd-pack/r24-4x/`. Each unique image is upscaled once. |
| `make_pack.py` | Builds a keyed texture pack from a dump folder, choosing the method per class. |

What `upscale.py` does:

- It keeps file names exactly. `IN/x.png` becomes `OUT/x.png`; the name is the pack key.
- It never flips or reorients anything.
- It skips files that are already done. `--force` redoes them.
- **Tiled inference.** The image is padded by `--pad` px of context (24 px by default). It is
  then cut into `--tile` cores (256 by default); each core runs with its context and only the
  core is kept, so there are no tile seams.
- **Tileable textures.** `--wrap auto` tests whether opposite edges continue each other. If
  they do, the texture is wrap-padded and the result still tiles. The bake-off sheets show no
  seams.
- **Alpha.**
  - The colour of transparent pixels is first edge-bled from the opaque ones. RGB is
    upscaled, and alpha is upscaled on its own path.
  - For near-binary (cut-out) alpha this is `contour`: Lanczos, then a contrast curve around
    50%. That gives smooth hard edges where the model gave a staircase.
  - Soft alpha uses Lanczos.
  - `--alpha model` sends alpha through the model instead.
  - `--bleed-below N` treats pixels with alpha below N as unknown colour. It is opt-in, for
    colour-key fringes.
- **Sharing the machine.** `--duty 0.75` rests 25% of the time. `torch.mps.empty_cache()` runs
  after each image. The output prints s/MP and peak GPU memory.

## Reproduce

```sh
cd ~/cat-in-the-hat-port
/opt/homebrew/bin/python3.12 -m venv tools/upscale/.venv
tools/upscale/.venv/bin/pip install torch torchvision spandrel safetensors pillow numpy
tools/upscale/fetch_models.sh                       # all models in models.tsv, checksummed
PY="tools/upscale/.venv/bin/python -I"

# inputs
$PY tools/upscale/extract_r24.py play hd-pack/r24-orig      # reads the game read-only
$PY tools/upscale/make_testset.py                           # hd-pack/bakeoff/inputs/{r24,textures,synthetic}
$PY tools/upscale/classify.py hd-pack/dump/all-files   hd-pack/bakeoff/class/all-files.csv
$PY tools/upscale/classify.py hd-pack/dump/clock-route hd-pack/bakeoff/class/clock-route.csv
# (inputs/dumps = 16 clock-route keys, inputs/allfiles = 36-key stratified sample of all-files,
#  listed with classes in inputs/allfiles/SAMPLE.csv)

# bake-off and sheets
SETS="r24 textures synthetic dumps allfiles" tools/upscale/bakeoff.sh          # all models
$PY tools/upscale/sheet.py --inputs hd-pack/bakeoff/inputs --runs hd-pack/bakeoff/out \
    --out hd-pack/bakeoff/sheets --at r24/photo-cat.png=300,150 r24/photo-face.png=260,230

# deliverables
$PY tools/upscale/r24_pack.py "$PWD" ultrasharp-v2                 # -> hd-pack/r24-4x/<archive>/<NAME>.png
$PY tools/upscale/make_pack.py hd-pack/dump/clock-route hd-pack/bakeoff/class/clock-route.csv \
    hd-pack/packs/clock-route-4x                                   # per-class plan, see below
```

One-off use: `$PY tools/upscale/upscale.py -m pbrify-v4 IN_DIR -o OUT_DIR [--tile 192] [--duty 0.75]`.

## Classes

`classify.py` uses measurable features plus the names in `files.csv`. The first match wins.
The montages were checked by eye and the classes hold up.

| Class | Rule | all-files keys (MP) | clock-route keys |
|---|---|---|---|
| fullscreen | 640x480 / 640x512 (R24 screens) | 46 (15.1) | 2 |
| font-ui | names HUD*, NHUD*, BMPFONT, SELECTOR, XBOX, SYSTEM, MU..., or 256x1024 | 16 (0.9) | 2 |
| particle | R8G8B8A8 with soft alpha, or names with PART/STAR/GLOW/BUB... | 62 (1.9) | 15 |
| tiny | a side of 32 px or less | 72 (0.07) | 10 |
| flat | per-channel std < 6 (almost one colour) | 233 (12.1) | 27 |
| cutout | alpha (mostly 1-bit P8 colour-key: foliage, fences, sprites, hair cards) | 231 (9.6) | 23 |
| world-tile | opaque and tileable | 383 (17.8) | 21 |
| atlas | other opaque: character skins, props, packed atlases | 859 (43.8) | 62 |

The real dumps are palettised but **not dithered**: they are smooth sources quantised to 256
colours. The Floyd-Steinberg dithered synthetic set is therefore a worst case and not
typical of the game.

## Bake-off

The inputs were:

- 8 R24 images: loading screen, legal text, two logos, two photos and two concept paintings.
- 4 images from `Textures/`: DXT1, DXT5 cube faces and a normal map.
- 15 synthetic palettised crops: each at 256 colours, plain and with Floyd-Steinberg dither,
  plus one tileable.
- 16 Clock-route dumps.
- **36 all-files keys as the main set:** 8 atlas, 7 world-tile, 7 cutout, 4 font-ui,
  4 particle, 3 flat and 3 tiny.

Every model ran at 4x on every set. Results were judged on the sheets. Speed is measured
inference on MPS at tile 256 with `--duty 0.75` (the rest time is not counted). It varied
with GPU contention from the other agents.

The "colour error" column is the mean absolute difference per 8-bit channel between the
original and the output box-downscaled back to the original size. It is measured over
opaque pixels on the 36 all-files keys; the r24 value is in brackets. Lower means more
faithful.

| Model (id) | Arch | Licence | s/MP | Peak GPU | Colour error | Strengths | Weaknesses |
|---|---|---|---|---|---|---|---|
| 4x-PBRify-UpscalerV4 (`pbrify-v4`) | DAT2 | CC0 | 36-65 | 4.3-5.3 GB | 2.3 (1.1) | Faithful, crisp, natural detail on wood, leaves, fabric, props. Concept art and hair good. Wraps cleanly. | Slightly over-defines lashes; adds skin grain and faint paper grain to smooth paint. Reads Floyd-Steinberg dither as texture. Slow. |
| 4x-PBRify-RPLKSRd-V3 (`pbrify-rplksrd-v3`) | RealPLKSR | CC0 | 4-9 | 1.1-3.3 GB | 4.2 (2.2) | 10x faster. Removes dither and banding. Cleanest font glyphs and hard-edged props/HUD. | **Invents dark marble-like cracks on low-contrast embossed tiles** (white wood grain) and mottles soft grass. Brightens about 3 levels, most in R and B. Slightly soft on photos. |
| 4x-UltraSharpV2 (`ultrasharp-v2`) | DAT2 | CC-BY-NC-SA-4.0 | 36-70 | 4.3-5.3 GB | 2.3 (0.7) | Most natural on photos and faces; best on R24 photos, logos and art. Most faithful colour. | **Restyles blurry grass into crunchy leaf texture**. Soft on fine foliage. Reads dither as texture. Non-commercial licence. |
| 4xTextures_GTAV_rgt-s (`gtav-rgt-s`) | RGT-S | CC-BY-4.0 | 38-81 | 5.9-6.9 GB | 4.8 (4.5) | Crisp edges. | **Pink cast** (G down about 4.5 levels): whites turn pink. Crosshatch on leaves, vertical streaks on gradients, keeps dither stipple. Slowest, most memory. |
| 4xTextures_GTAV_rgt-s_dither (`gtav-rgt-s-dither`) | RGT-S | CC-BY-4.0 | 48-90 | 5.9-6.7 GB | n/m (r24 only) | Crisp. | Same as rgt-s; did not clear the dither on our dithered set. |
| 4x-Nomos8kSC (`nomos8ksc`) | ESRGAN | CC-BY-4.0 | 10-22 | 2.1-3.1 GB | 3.4 (2.1) | Pleasant fine grain on grass and paint. Good middle speed. | Soft and painterly. Adds speckle grain to smooth surfaces. |
| RealESRGAN_x4plus (`realesrgan-x4plus`) | ESRGAN | BSD-3 | 10-21 | 2.1-6.4 GB | 4.5 (2.3) | Clean edges and text. | Waxy faces. Flattens paint and wood into plastic panels; invents lines. |
| 4x-Remacri (`remacri`) | ESRGAN | CC-BY-NC-SA-4.0 | 10-17 | 2.1-3.1 GB | n/m | Natural hair. | Turns dither into crosshatch and JPEG blocks into texture; scribbles. |
| 4x-UltraSharp v1 (`ultrasharp`) | ESRGAN | CC-BY-NC-SA-4.0 | 10-19 | 2.1-3.1 GB | n/m | Sharp. | Invents crunchy noise and scratches. |
| RealESRGAN_x4plus_anime_6B (`realesrgan-anime6b`) | ESRGAN | BSD-3 | 3-7 | 2.1-6.4 GB | n/m | Fast. | Restyles everything as cartoon/oil paint with invented outlines. |

n/m = not measured on all-files. Those models were dropped after the first four sets.

### Verdict by class

| Class | Recommended | Why / alternatives |
|---|---|---|
| **Full-screen art (R24)** | **UltraSharpV2** | Most natural and most faithful on photos, faces, logos and concept art. PBRify V4 is the CC0 alternative, a little grainier on skin. Text was legible with every model. |
| **World textures** (world-tile) | **PBRify V4** | Faithful, adds plausible detail, and wraps cleanly. RPLKSRd hallucinates cracks on low-contrast tiles; UltraSharpV2 restyles grass. |
| **Characters, props, atlases** | **PBRify V4** | Good on props and skins. Faces are slightly over-defined but acceptable at in-game size. For portrait-like skins where that matters, use UltraSharpV2. |
| **Cut-outs** (foliage, fences, hair) | **PBRify V4** + `contour` alpha | Sharpest veins and edges. Contour alpha removes the model's staircase. |
| **UI / text** (font atlas, HUD, selector) | **PBRify-RPLKSRd-V3** | Cleanest glyph edges with no invented texture. Small text still needs a redraw (below). |
| tiny (32 px and below) | RPLKSRd-V3 4x | Costs nothing (the whole all-files class is 6 MB at 4x), and the HUD icons gain. |
| particle (soft alpha) | **skip** | Soft blobs and clouds look the same through Lanczos or any model, and RGT tints them pink. The bilinear-filtered original already looks right. |
| flat (std < 6) | **skip** | Nothing for a model to add. These are about 1 GB of GPU memory at 4x for all-files, for no visible change. |
| normal maps (e.g. `hazen`) | Lanczos + renormalise | General models are not trained for vector data. There are none in the dumps so far. |

**4x or 2x?** 4x is worth it for world tiles, atlases, cut-outs, UI and full-screen art.
Particles and flat textures gain nothing even at 2x, so skip them. Tiny textures are cheap at
4x.

If GPU memory matters more than detail, the next step down is atlas at 2x. Atlas is the
largest class: 3.5 GB at 4x for all-files against 0.9 GB at 2x. Measured costs as RGBA8 with
mips:

- All-files at 4x for everything would be 8.2 GB. The per-class plan (skipping particle and
  flat) brings it to 7.1 GB.
- Clock-route at 4x for everything would be 594 MiB. The plan brings it to 446 MiB (see below).

## Deliverables

- `hd-pack/r24-orig/<archive>/<NAME>.png`: the 64 decoded R24s (46 unique), upright RGB.
- `hd-pack/r24-4x/<archive>/<NAME>.png`: all 64 at 4x (2560x2048, XBOX_LEGAL 2560x1920) with
  UltraSharpV2; `MODEL.txt` records the model.
  - These are upright, named by archive and name. They are **not** pack-keyed.
  - For the loader the key is `1e_640x512_<fnv64 of the 640*512*4 bytes at 0x80>`, and the
    stored order is bottom-up. So the pack copy is this image flipped vertically, or the same
    model run on the dumped key image as-is (that is what `make_pack.py` does for the two
    R24 keys on the Clock route).
- `hd-pack/packs/clock-route-4x/<key>.png`: the first real pack, plus `PACK.csv`
  (key, class, method, scale, in_w, in_h, gpu_bytes). It has 120 PNGs (83 MB on disk) for the
  162 keys and was built in 262 s.
  - It costs 445 MiB of GPU memory, against 594 MiB if every key were 4x and 37 MiB for the
    originals as RGBA8.
  - Checks: every size is an exact 4x, and orientation is kept (the median colour error
    against the original is 2.2 levels).
  - Plan:
    - world-tile, atlas, cutout: PBRify V4 at 4x
    - font-ui, tiny: RPLKSRd-V3 at 4x
    - fullscreen: UltraSharpV2 at 4x
    - **skipped:** particle (15 keys) and flat (27 keys). These have no PNG in the pack, so the
    game keeps the original.

## Failure cases and hand touch-up

- **Dithered sources** (Floyd-Steinberg). DAT, RGT, Remacri and UltraSharp read the dither as
  texture: lumpy glyphs and stipple. RPLKSRd-V3 removes it. Real dumps are not dithered, so
  this matters mainly for any dithered art found later.
- **Low-contrast embossed tiles.** RPLKSRd-V3 invents cracks and x4plus turns them into
  plastic panels. Use PBRify V4.
- **Blurry organic tiles** (grass). UltraSharpV2 invents a different leafy texture.
- **Noisy organic atlases** (hedge/grass, e.g. `0b_256x256_f924b13f2a1ba7fe_5197cbd4`).
  PBRify V4 turns soft noise into crisp, higher-contrast leaves. This is plausible but a
  visible change of look, and it is the largest colour change in the Clock-route pack (10.9
  levels). Review these in game; if they look too busy, use Lanczos or UltraSharpV2.
- **Pink cast** with RGT-S models, on whites and soft particles.
- **1-bit alpha through a model gives staircase edges.** This is fixed by `contour` alpha,
  the default (see `hd-pack/bakeoff/alphatest/sheets/`).
- **Magenta colour-key fringe** baked into the RGB at partial alpha (fence `e0e...`). Automatic
  defringe is unsafe because some petals really are magenta. Use `--bleed-below` per texture,
  or retouch in Photoshop.
- **Text too small to recover.** The "CUPCAKE-INATOR" lettering in GALLERY33 cannot be
  recovered by any model and needs an Illustrator redraw.
- **Font atlas and HUD.** BMPFONT and the HUD glyphs upscale cleanly but stay soft. A
  vector redraw in Illustrator (or rebuilding the font atlas from a matching typeface) would be
  the real HD fix.
- **Faces** in the R24 gallery photos and HUD portraits. Models add grain or lashes. Check them
  in Photoshop if they will be seen full screen.
- **Normal / distortion maps.** Do not run them through these models.

## Best sheets to look at

Sheets are in `hd-pack/bakeoff/sheets/`; the names are `<set>__<file>[__cropN].png`.

- Photos: `r24__photo-face.png`, `r24__photo-cat.png`
- World tiles:
  - `allfiles__0b_256x256_c01a4c34641b1af3_4b1239f5__crop0.png` (RPLKSRd cracks; wrap seam
    at centre)
  - `allfiles__0b_256x256_cf4b90a1003abd65_8b992525__crop1.png` (UltraSharpV2 grass restyle)
- Cut-outs: `allfiles__0b_256x256_e80f4d17228ec065_c7850e50.png` (leaves)
- Character: `allfiles__3c_128x256_f7e3bcec213371da.png` (the Cat's HUD face)
- Props: `allfiles__0b_128x128_8ff77ed581ea1787_9b6c60b8.png` (RGT pink background)
- Particles: `allfiles__3c_256x256_70188dada5c99c39.png` (no model beats Lanczos)
- Font: `dumps__3c_256x1024_967bd55195de9368.png`
- Dither stress: `synthetic__dialogue-font_q256fs.png`
- Alpha: `hd-pack/bakeoff/alphatest/sheets/`

Timing per model and set: `hd-pack/bakeoff/timing.log`.

## Time estimate: about 2,000 textures at 256x256 (131 MP)

| Choice | Inference | With `--duty 0.75` |
|---|---|---|
| RPLKSRd-V3 for everything | 9-20 min | 12-26 min |
| PBRify V4 / UltraSharpV2 (DAT) for everything | 1.3-2.4 h | 1.8-3.2 h |

The actual all-files dump is 101 MP over 1,902 keys. With the per-class plan:

- PBRify V4 on 71 MP: about 45-80 min, or about 1-1.7 h with the duty rest.
- The 46 R24 screens at 15 MP with UltraSharpV2: about 15 min.
- Everything else: seconds.

The ranges come from GPU contention by other jobs on this shared machine.

## Determinism

The same input, model and settings give byte-identical output on this machine. This was
checked by re-running `0b_256x256_04b9d5172072f3a6_4c4ba3f3` with PBRify V4 and running
`cmp` against the pack copy. The duty setting does not change the bytes. The run is fp32 with
no random ops and a fixed tile order. Other torch or macOS versions may differ in the last bit.
