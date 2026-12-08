# Texture dumping and HD texture packs: the runtime side

Agent report, 2026-11-24. The work was built and run in `recompose-tex/`, a private clone of the runtime. The main tree (`recompose/`) was read and never edited, built or run. The shared change is `patches/0007-texture-dump-and-pack.patch`. `git apply --check` against `recompose/` as it is on 2026-11-25 (0001 to 0006 applied) passes. 0007 touches none of 0006's files. The patch has not been applied. Everything ran on this Mac with the user's own disc files. Nothing was uploaded.

Two switches, both off by default:

| Switch | What it does |
|---|---|
| `RECOMP_TEX_DUMP=<dir>` | Writes every texture the title binds once to `<dir>/<key>.png`, and adds one line per texture to `<dir>/index.csv`. |
| `RECOMP_TEX_PACK=<dir>` | When `<dir>` (or any folder under it, up to 8 levels deep) holds `<key>.png`, the host draws that image instead of the guest texels. |

The two switches can be used together. With neither set, every new branch is skipped and the texture cache does exactly what it did before (see "Verification").

## 1. Where it hooks in

All the changes are in the shadow renderer's texture cache, `src/hle/hle_d3d8_texture.c`. The new code is `src/hle/hle_d3d8_texpack.c`/`.h`. The cache has three places where it makes or remakes a host texture from guest texels, and each of them now calls `texpack_for()`:

1. **A new texture** (`host_texture`, the miss path).
2. **A texture whose texels changed**: `entry_reupload`, called from the bind path and from `refresh_bound`.
3. **A P8 texture baked through a palette** (`bake`). This covers the first bake after upload, a rebake, and **each per-palette variant** that `sync_palette` makes. P8 is keyed here, and not at creation, because a P8 key includes the palette, and the palette is only known at the draw.

`texpack_for()` computes the key, dumps the texture if it has not been dumped yet, and asks the pack for a replacement. When the pack has one, the pack's texture becomes the entry's host texture (`swap_host` also moves any stage that holds the old one), and the entry is marked `hd`. Nothing uploads guest texels into an `hd` entry. A later change of texels remakes it, either as another pack texture or as a plain one again.

The following textures are never dumped or replaced:
- render targets (`rendered`);
- the frame buffer (`framebuffer`);
- formats outside the allow-list below.
- **dynamic textures**: a texture whose texels are rewritten twice within 120 swaps is treated as dynamic from then on, and the log says so once (`[TEXPACK] texture 0x... changes from frame to frame`). On this route no texture was dynamic. The movies go through the overlay path and never reach the cache.

A replaced host texture is not released at once. It goes to a small graveyard and is released 3 swaps later. Frame interpolation and the recorded-call list can still name it within the frame.

The cache's memory budget still counts an `hd` entry at the title's size, so evictions happen exactly as they do without a pack. The pack's images are counted apart, and the five-second report prints them: `[HLE-D3D8] texture pack: N entries drawn from the pack, X MB of host images` and `[TEXPACK] N replaced (X MB made, T ms loading), M not in the pack, K unusable`.

### The title still sees its own size

The replacement is made by `d3d8_CreateTextureScaledRGBA()`, which is new in `src/d3d/d3d8_resources.c`. It builds a `D3D8Texture` that has:
- the **title's width and height** and the title's level count in its fields;
- `host_scale = N`;
- an RHI image of `N*w x N*h` with the pack's full mip chain.

`d3d8_base_size()` therefore still returns the title's size. Linear (texel-addressed) formats take their texture-coordinate scale from that size, so a `LIN_` replacement at any multiple covers exactly what the original covered. This was checked with the 640x480 `LIN_X8R8G8B8` legal screen at 2x and 4x (section 5).

The texture claims `A8B8G8R8`, or `LIN_A8B8G8R8` for a linear original. That is the format whose host image is `R8G8B8A8_UNORM` with no conversion, so the PNG's bytes go straight up. `sys_mem` holds a zeroed title-size buffer, so a `LockRect` stays in bounds. Nothing ever re-uploads into it.

## 2. The key

```
<fmt>_<w>x<h>_<texel hash>             every format but P8
<fmt>_<w>x<h>_<texel hash>_<pal hash>  P8
```

- `fmt` is the Xbox `D3DFORMAT` byte as two lowercase hex digits (`0b` P8, `3c` R8G8B8A8, `3b` B8G8R8A8, `1e` LIN_X8R8G8B8, ...).
- `w`, `h` are the title's level-0 size, in decimal.
- **texel hash**: 64-bit FNV-1a (offset `0xcbf29ce484222325`, prime `0x100000001b3`) over the bytes of **level 0 only, as stored in guest memory**:
  - **Swizzled formats**: the first `w*h*bpp` bytes from the texture's data address, in their swizzled order, with no unswizzling.
  - **Linear formats**: each of the `h` rows' `w*bpp` bytes in order. The pitch padding is left out.
  - **DXT formats**: the `ceil(h/4)` rows of 4x4 blocks, `ceil(w/4)` blocks each, as stored.
  - Lower mip levels are not hashed. They are a function of level 0 in every file this game ships.
- **pal hash** (P8 only): 32-bit FNV-1a (offset `2166136261`, prime `16777619`) over the bytes of palette entries `0..m`, 4 bytes each, as stored (a `D3DCOLOR`, which is B, G, R, A in memory). `m` is the largest index that level 0 uses. Entries the texture never reads do not split the key. With no palette set, the device's grey ramp is hashed, where entry `i` is `0xFF000000 | i*0x010101`.
- All hex is lowercase and zero-padded: 16 digits for the texel hash, 8 for the palette hash.

Examples: `0b_256x256_02b54afdd47c3a46_870786c5` (a grass texture), `3c_256x1024_967bd55195de9368` (the font atlas), `1e_640x512_128a56ae3ba3134b` (`LOADSCR.R24`).

The key depends on content alone. It does not use the guest address, load order or time, so it is the same in every run and can be computed without running the game.

### Offline keys from the disc files

`hd-pack/runtime-tools/blt_keys.py` computes the same keys from the game's own files. It reads `.BLT` bundles (layout from `docs/agents/render-internals.md` Q6 and `tools/analysis/blt.py`) and `.R24` pictures inside every `.wad/.inf` under `game/data`.

```
.venv/bin/python -I hd-pack/runtime-tools/blt_keys.py recompose-tex/games/catinthehat/data \
    --out keys.csv [--dump hd-pack/dump/clock-route] [--png <dir>]
```

For a BLT entry, the texel bytes are `data[dataOffset : dataOffset + w*h*bpp]` and the palette is `data[paletteOffset : +1024]`. For an R24 file they are `w*h*4` bytes at offset 0x80 (pitch is `w*4`, so there is no padding).

Run over the whole disc, it found:
- **6229 textures in 1902 distinct keys**: 1737 P8, 119 R8G8B8A8, 46 LIN_X8R8G8B8.
- 14 `A8` (0x19) textures that it does not key, because the runtime does not handle that format (section 7).

Against the runtime dump of the route:
- **160 of the 162 keys match**, and all 160 are **pixel-identical** to the runtime's PNGs.
- The 2 that do not match are `B8G8R8A8` 64x64 textures (`3b_64x64_7c2d336aa17ce480`, first seen at swap 1, and `3b_64x64_b9216f28fa953d7d`). They are in no file, so the game generates them at run time.

So the game does not modify its file textures or palettes after loading them, and an offline tool can name and upscale every texture in the game without playing the 36 levels. `hd-pack/dump/all-files/` holds all 1902 as PNG, plus `files.csv` mapping each key to its bundle, index and (where the BLT has one) its name.

The same texel set can appear under several palettes, and each combination gets a key of its own. Five texel sets do this on the disc, for example the Clock and Fridge levels sharing one 256x256 sheet. In memory, no P8 texture on the route was drawn under more than one palette: 138 keys over 138 texel sets.

## 3. `RECOMP_TEX_DUMP`

- Each key is written once, as `<key>.png`, together with one `index.csv` line. A key already in the folder, from this run or an earlier one, is not written again. The folder's existing `index.csv` is read at start, so the folder accumulates across runs and routes.
- **What the PNG holds**: the top level, decoded to RGBA8 as the host samples it.
  - Palette expanded.
  - Straight alpha.
  - The X of X8 formats is forced to 255.
  - Channel order as the title means it: R8G8B8A8, B8G8R8A8, A8B8G8R8, 565, 1555, 4444 and the luminance formats all come out as R, G, B, A.
  - DXT is decoded with the renderer's own block decoder.
- The PNG is written by a small built-in encoder, uncompressed (stored deflate), with no dependency. That is fast and lossless; recompress it offline if size matters (29 MB for this route).
- **`index.csv` columns**: `key, file, width, height, format (hex), format_name, levels, linear, texel_hash, palette_hash, stage, first_swap, first_ms, tag`. `RECOMP_TEX_DUMP_TAG=<text>` fills `tag`, which can name the route.
- **Orientation**: rows are written in texel order, so v=0 is the top of the PNG. Many of this game's textures are stored bottom-up, for example the legal screen, the loading screen and the font atlas. Their PNGs look upside down, and a replacement must keep that orientation.

## 4. `RECOMP_TEX_PACK`

- **File format: RGBA PNG** (8-bit, any colour type that `stb_image` reads; `third_party/stb` is already in the tree). The file is named `<key>.png` and may sit in any sub-folder of the pack, so packs can be organised by level. When two files have the same key, the first path in sort order wins, and the log says how many such duplicates there are.
- **Size**: any whole multiple `N` of the title's size, the same in both directions, up to 16384. A non-multiple, a non-uniform multiple or an unreadable file is logged once (`[TEXPACK] <path>: ... the original is used`). The original is then used for the rest of the run.
- **Mips**: the full chain down to 1x1 is generated at load. Each level is a 2x2 box filter, weighted by alpha so that colour under alpha 0 does not bleed into cut-out edges. The chain is longer than the title's 1 to 3 levels. With no `MAXMIPLEVEL` clamp in the host sampler, a distant surface reaches lower levels than the original had. That is more correct (no aliasing) and looked right in every screenshot.
- **Alpha**: kept as is, except that for formats whose host image has no alpha (X8R8G8B8, R5G6B5, L8) it is forced to 255, as the original sampled.
- **Formats replaced**: the 8888 family (A8R8G8B8, X8R8G8B8, A8B8G8R8, R8G8B8A8, B8G8R8A8), R5G6B5, A1R5G5B5/X1R5G5B5, A4R4G4B4, R5G5B5A1, R4G4B4A4, L8, AL8 and A8L8 (swizzled and LIN_), P8, and DXT1/3/5. A replacement is always stored as RGBA8.

### Why PNG for v1, and what comes after

PNG is lossless, every tool and upscaler reads and writes it, and the loader needs nothing that is not already in the tree. Its costs:
- **Decode time**: about 3 ms per texture at 4x on this Mac (515 ms for the route's 179 loads at native resolution, 1017 ms at `RECOMP_RES_SCALE=4` with the GPU busier).
- **Memory**: a 4x RGBA8 pack with full mips is 16 x 1.33 = about 21 times the size of an 8-bit original. This route's textures went from about 39 MB to **700 MB of host images**.

A large pack should ship in a **GPU block-compressed format with pre-built mips**. On Apple Silicon the renderer runs on MoltenVK over Metal, and Metal on M1 and later supports both:
- **BC7**: `textureCompressionBC` is exposed by MoltenVK on Apple Silicon Macs.
- **ASTC** (4x4 to 8x8).

BC7 is the better choice for a pack meant to run on both Windows and Mac. ASTC 4x4 matches it in quality on Apple hardware, and 6x6 halves the size again. Either one gives 8 bits per texel instead of 32, so 700 MB becomes about 175 MB, and the time spent building mips disappears.

What the loader would need for that:
- read DDS (BC7) or KTX2 (BC7/ASTC) with their mips;
- check that the device has the format, and fall back to the PNG next to it if not;
- create the RHI image with the compressed format and upload each level by blocks. `rhi_image_update` takes a pitch and box, so this is a format-table addition, not a new path.
- `d3d8_CreateTextureScaledRGBA` would take a host format argument.

The key and the folder layout would stay as they are.

## 5. Verification

The route is the one the other agents use: front end, logos, legal screen, hub with dialogue, and into the Clock level. It is 175 s, scripted by the same `RECOMP_INPUT_SEQ` (`tools/run-tex.sh <tag> 175 "$SEQ" 5000 ...`). Screenshots are taken every 5 s and are 1280x960 (the window). All are under `recompose-tex/games/_pipeline/catinthehat/<tag>/shots/fNNN.png`. In them, f003/f004 are the legal screen, f016 is the hub dialogue and f029 is the Clock level.

| Run (tag) | Switches | Swaps in 175 s | Peak RSS / footprint |
|---|---|---|---|
| `tx-base` | none | 8287 | not sampled |
| `tx-dump1` | dump | 8649 | not sampled |
| `tx-dump2` | dump into `hd-pack/dump/clock-route` | 8803 | 286 MB / 502 MB |
| `tx-pack1` | test pack | 8561 | 819 MB / 1882 MB |
| `tx-pack4` | test pack, `RECOMP_RES_SCALE=4` | 8618 | 681 MB / 1960 MB |
| `tx-base4` | none, `RECOMP_RES_SCALE=4` | 8082 | 297 MB / 570 MB |
| `tx-bad1` | malformed pack (70 s run) | | |

Neither dumping nor the pack costs a measurable number of frames. Run-to-run spread is about 5%, and the pack runs are inside it. Loading cost is the `ms loading` figure above. It is spread over level loads, which already stall.

**Memory is the real cost.** The pack's host images were 700 MB, while the footprint rose by about 1.4 GB: 570 MB to 1960 MB at 4x (`tx-base4` against `tx-pack4`), and 502 MB to 1882 MB at native resolution. The likely reason for the excess was found by reading the code, not by measuring it. `rhi_vulkan.c`'s per-frame upload ring (`ring_alloc`) grows to hold everything uploaded in one frame and never shrinks. A level load that creates a hundred 4x textures in one frame leaves that much staging memory allocated. Trimming the ring after a large frame, or capping pack loads per frame, would recover it. That change belongs to the renderer and was not made here.

**Dump.**
- Route: 162 textures, 29 MB of PNG, all decoded without failure.

  | Count | Format | Size | Levels |
  |---|---|---|---|
  | 78 | P8 | 256x256 | 3 |
  | 30 | P8 | 128x128 | 1 |
  | 18 | P8 | 64x64 | 1 |
  | 8 | P8 | 32x32 | 1 |
  | 3 | P8 | 256x256 | 1 |
  | 1 | P8 | 16x16 | 1 |
  | 7 | R8G8B8A8 | 64x64 | 1 |
  | 6 | R8G8B8A8 | 256x256 | 1 |
  | 3 | R8G8B8A8 | 128x128 | 1 |
  | 2 | R8G8B8A8 | 32x32 | 1 |
  | 1 | R8G8B8A8 | 256x1024 | 1 (font) |
  | 1 | R8G8B8A8 | 128x256 | 1 |
  | 2 | B8G8R8A8 | 64x64 | 1 |
  | 1 | LIN_X8R8G8B8 | 640x480 | 1 (legal) |
  | 1 | LIN_X8R8G8B8 | 640x512 | 1 (loading) |

- Alpha:
  - P8: 109 opaque, 7 binary cut-outs, 22 graded.
  - R8G8B8A8: 4 opaque, 4 binary, 12 graded.
- **Stability**: two runs dumped 157 and 162 keys. The 156 keys both reached are **byte-identical PNGs**. The remainder are late-route textures that one run reached and the other did not, because route timing varies.
- **Decoding**:
  - The 160 keys found on disc are pixel-identical to an independent decode of the files (section 2).
  - The font atlas shows the controller button colours in the right channels (B red, X blue, A green, Y yellow).
- Dumping alone leaves the picture unchanged. The legal-screen frames f004 and f005 are pixel-identical between `tx-base`, `tx-dump1` and `tx-dump2`.

**Synthetic pack** (`hd-pack/test-pack/`, 162 files at 4x, no AI): built by `hd-pack/runtime-tools/make_test_pack.py hd-pack/dump/clock-route hd-pack/test-pack --scale 4`. Each texture is:
- upscaled 4x, nearest neighbour;
- tinted toward a colour taken from its key;
- given a dark grid line every 16 HD texels, which is finer than an original texel and so is only sharp where the HD level is really sampled;
- given a solid red block in its top-left (row 0) corner, which marks orientation and every repeat of a tiled surface.

Alpha is unchanged.

What the screenshots show:
- `tx-pack1/shots/f029.png` and `tx-pack4/shots/f029.png` (Clock level):
  - every level surface is tinted and gridded;
  - red blocks repeat on each tile of the curtains, carpet and wood, so mapping and wrap are right;
  - the grid is continuous across tile seams;
  - on the carpet it fades evenly to an average tone with distance, with no moiré, which shows that the mip levels are chosen and built correctly;
  - the clock face, the hands and the signpost keep their alpha cut-outs exactly;
  - at 4x the grid is crisp texel for texel, so the HD level really is what is sampled.
- `tx-pack1/shots/f016.png` (hub): the wallpaper, rugs, characters and the dialogue font are all replaced, and the font atlas's alpha still cuts the letters cleanly.
- `tx-pack1/shots/f004.png` and `tx-pack4/shots/f004.png` (legal screen, 640x480 `LIN_X8R8G8B8` at 4x = 2560x1920):
  - the image fills the screen exactly, so the texel-space coordinates use the title's size;
  - the red block sits at the bottom left, as the texture's row 0 should.
- 179 replacements; 1 "not in the pack". That is `3b_64x64_e763...`, which only `tx-dump1` reached; the second dump never saw it, so it is not in the pack.
- A single frame cannot show shimmer, only its absence of moiré. Motion was not recorded.

**Malformed pack** (`tx-bad1`, a pack in the scratchpad with four files):
- a 300x300 file for a 256x256 texture;
- a 512x768 file for a 256x256 texture;
- a file that is not a PNG;
- a valid 2x legal screen in a sub-folder.

Result:
- each bad file produced exactly **one** log line naming its path and the reason, and the original was drawn;
- the sub-folder file was found and drawn at 2x;
- `[TEXPACK] 2 replaced ..., 3 unusable`.

**No pack, no dump**: with both switches unset, `texpack_any()` is 0. Every call site then runs the old statements unchanged:
- the miss path creates and uploads as before;
- the change path still `upload`s and clears `pal_sum`, both through `entry_reupload` and directly;
- the graveyard stays empty.

The legal-screen frames above are the same picture with and without dumping.

## 6. Files

- **Shared** (in the patch):
  - `src/hle/hle_d3d8_texpack.c`, `src/hle/hle_d3d8_texpack.h` (new);
  - `src/hle/hle_d3d8_texture.c`;
  - `src/hle/CMakeLists.txt` (the new source; `third_party/stb` on the include path);
  - `src/d3d/d3d8_resources.c` (`d3d8_CreateTextureScaledRGBA`);
  - `src/d3d/d3d8_internal.h` (its declaration).
- **Tools** (`hd-pack/runtime-tools/`, numpy from `.venv`):
  - `make_test_pack.py`: the synthetic pack;
  - `blt_keys.py`: offline keys, PNG export and a check against a dump;
  - `dump_summary.py`: counts by format and size;
  - `pngio.py`: a numpy PNG reader and writer;
  - `rss-sample.sh`: peak RSS and footprint of a run.
- **Data**:
  - `hd-pack/dump/clock-route/`: the route dump, the input for the upscaler;
  - `hd-pack/dump/all-files/`: every disc texture, keyed, with `files.csv`;
  - `hd-pack/test-pack/`.

## 7. Limits and what is left

- **Not replaced**:
  - **cube and volume textures** (the cache skips them before this code);
  - **A8**: 14 textures on the disc, none on this route. The shader generators treat an A8 stage as alpha-only by its format, and a replacement that claims A8B8G8R8 would lose that. It needs an R8 host image or a flag carried to the combiners.
  - the two-channel, bump, YUV, float and depth formats;
  - **dynamic textures**.
- **16-bit formats** (565, 1555, 4444) are dumped and replaced, but they are unverified because this game uses none. A replacement stores RGBA8, so it is 2x the bytes of the original before scaling.
- **P8 palette variants of one texture in memory** are handled by `bake()`, one key per palette, but the route never exercises them: 0 of 138 P8 textures were drawn under a second palette. On the disc, variants exist only across levels, as separate files.
- **Frame capture (F11) and replay** record the guest texels, not the pack's. A captured frame replays with the original textures.
- **Memory**: each replacement is decoded on the CPU at load, mips and all, and held only on the GPU. There is no streaming and no budget for pack images, and the upload ring grows as described in section 5. A full-game 4x RGBA8 pack would be several GB. Before shipping a large pack, the next steps are:
  - compressed files (section 4);
  - a per-frame load cap or an async loader thread;
  - an `hd` byte budget that evicts pack images first.
- **Reloads**: the same key met again (an entry evicted and remade, or a P8 re-bake) decodes the PNG again. A small decoded-image cache keyed by path would remove that.
- **Windows**: the code has a `FindFirstFileA` walk and no POSIX-only calls on that path, but it was not built or run there.
