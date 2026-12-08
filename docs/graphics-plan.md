# Graphics plan: making The Cat in the Hat look as good as possible

Written 2026-11-24, second version: the user wants every upgrade, with the best approach worked out for each. Everything under "Measured" was read from the game's files, the runtime's code or test runs. Effort figures are rough guesses.

## Measured facts

| Fact | Value |
|---|---|
| Native picture | 640x480, 4:3, 60 frames a second |
| Scene pass | Drawn into a 640x480 texture beside the device depth buffer, then composited with a soften pass |
| Resolution scale | 2x and 4x both render the front end and the clock level correctly (runs fix2, lvl2, lvl4; patch 0005). 4x is 2560x1920; the 256x256 shadow pass becomes 1024x1024 with it |
| Textures in use | About 180 uploaded on the way through the clock level; nearly all 256x256 or 128x128, 8-bit palettised, 3 mips |
| Textures on disc | Not loose files. They are inside 36 `.BLT` level bundles (248 MB) and 36 `.PAK` files (282 MB) in the game's own format. 64 `.R24` full-screen images (loading screens, menus) are separate |
| Vertex shaders | 8 files. Each multiplies the vertex by one combined world-view-projection matrix, but in different registers: `c[0..3]` (level, model, shadow, haze, sprite), `c[6..9]` (water), `c[12..15]` (bubble), `c[-42..-39]` (skinned characters, bones from `c[84]` up). `c[-38]`, `c[-37]` are the console's screen-space constants |
| Lighting | Baked everywhere. Levels pass vertex colour `v3` straight through (`level.xvu`). Props (`model.xvu`) pass baked colour `v3`, add a distance ramp from one point (`c[10]` through `c[11..13]`, scaled by `c[8].y`) in the second colour, and turn the normal `v2` into a texture coordinate (`c[15..18]`, then `*0.5+0.5` style through `c[19]`) for a lookup texture. Skinned characters (`matrixPaletteSkinning2.xvu`) take no normal at all: colour is baked `v0`, plus the same distance ramp. Checked 2026-11-25 with `tools/analysis/xvu_disasm.py` |
| Movies | 8 XMV files, 640x480, 269 s in total; the longest are `teaser` (93 s) and `intro1` (71 s). The runtime already decodes them through FFmpeg's libraries |
| Renderer | Has a final resolve pass with its own HLSL shader, compiled through DXC, and can read depth as a texture |
| Screen | 3024x1964, 120 Hz |

## The approach for each upgrade

### 1. Resolution: 4x, on now

`resolution_scale = 4` is set in `play/`. Every screen pixel is built from several samples, so this is also the anti-aliasing; forced MSAA would add little. Left to check: a hand-play pass, and fullscreen on the built-in screen.

### 2. Widescreen: widen the camera in the game's own code

The runtime's ready-made method scales one shader register. It doesn't fit here, because the camera matrix sits in four different registers depending on the shader, already multiplied into each object's matrix.

**Best approach:** find where the game builds its projection matrix (one place; every shader inherits it), widen it there, and tell the runtime with `xbox_D3D8ClaimHorPlus()`. The shadow pass has its own projection and must be left alone. The 2D layer (menus, HUD, text) goes through the runtime's `widescreen_2d` placement first; the leftover HUD source can anchor HUD pieces to the screen edges afterwards.

Effort: 2-4 days. Risk: objects culled at the old 4:3 edges popping in at the sides; the fix is widening the game's culling the same way.

### 3. HD textures: swap them in the renderer, never in the game

Putting bigger textures into the game's own files would overflow the console's 64 MB of memory, and the bundle format is unknown. So the game keeps loading its small textures, and the renderer shows a large one in its place.

1. **Dump.** When the runtime uploads a texture, write it as a PNG named by a hash of its pixels (and, for palettised ones, its palette). The texture cache already computes both.
2. **Collect.** Play or script through each of the 36 level bundles once.
3. **Upscale 4x** to 1024x1024, which also removes the 256-colour banding. Tool: chaiNNer (free, batch chains, runs on Apple Silicon) with models from OpenModelDB. Test three on one sample sheet and keep the best: 4x PBRify UpscalerV4 (made for 2000s-era game textures), 4x-Foolhardy-Remacri, 4xTextures_GTAV_rgt-s. Alpha channels are upscaled as separate images so cut-out edges stay clean.
4. **Hand work in Adobe.** Photoshop for textures the model gets wrong and for batch clean-up. Illustrator to redraw the font, button icons and HUD art as vectors; upscalers smear small text, and vector art stays sharp at any size.
5. **Load.** At upload, if `<hash>` exists in the pack folder, build the host texture from it. The renderer already supports a host texture larger than the game's (`host_scale`, used for render targets), so texture coordinates need no change. Packs are stored GPU-compressed with mips, or 180 textures a level would cost about 1 GB.

The 64 full-screen `.R24` images go through the same path with a photo or illustration model.

Effort: 1-2 weeks for dump and load. Upscaling is machine time plus review. Risk: waxy results on low-detail textures; every batch gets a before/after check.

### 4. Post-processing: a new chain before the final resolve

Built in the runtime, using the shader path the resolve already has:

| Effect | Why | Notes |
|---|---|---|
| Ambient occlusion | Adds contact shadow and depth to flat baked lighting; the biggest look change of the four | Works because the scene's depth is the device depth |
| Bloom | The game is bright and cartoony; a light bloom on the candy colours and lamps | Keep it mild |
| Colour grading | A lookup table applied to the frame | The table can be made in Photoshop or Lightroom and exported as a `.cube` file |
| Sharpening (CAS) | Recovers texture detail after the game's own soften pass | Cheap |

Effort: 3-6 days for the chain with the first effect, about a day for each further effect. Each has its own setting.

### 5. Movies: upscale offline, play the new file

1. Decode each XMV to frames with FFmpeg.
2. Upscale. First try Real-ESRGAN through `venhance` (free, built for Apple Silicon). If the live-action trailer and logos look painted, try SeedVR2 through ComfyUI, which is heavier but made for real footage.
3. Encode to H.264 or HEVC.
4. Small runtime change: when a replacement file with the movie's name exists in the mods folder, open it instead of the XMV. The player already decodes through FFmpeg's libraries, so any container works.

Effort: 2-4 days plus machine time (about 8,000 frames).

### 6. 120 Hz: needs a runtime extension first

Frame interpolation exists, but it expects one projection register plus a run of plain model matrices. This game uploads a full combined matrix per object, in a register that depends on the shader. The interpolator needs a per-shader table saying where each matrix is, and a blend for combined matrices. Bones (`c[84]` up) need the same.

**Done 2026-11-25 (patches 0017, 0018, 0022; `frame_interp = 2`, on in `play/`).** Each draw carries its own matrix and bone palette. Camera, level, objects and bone-animated characters blend. Since patch 0022, creatures animated in their own vertex data (the hall plant, the tree creature) blend too: their positions are interpolated between the two frames' copies of the vertex data, and a draw whose vertices jump more than 1/16 of its size keeps the newer frame (`interp_vertices = 0` turns it off).

### 7. Shadows

Mostly done by the resolution scale: 1024x1024 at 4x instead of 256x256. What remains is a soft edge, which is a small change to the shadow pixel shader as part of item 8.

### 8. Shaders: replace the host version, keep the game's

The runtime turns each game shader into a host shader. A per-title table keyed by the shader's hash can substitute a hand-written one:

| Shader | Upgrade |
|---|---|
| `model` | Not possible as first planned: there are no light constants, and skinned characters carry no normals. **Done instead:** a depth-edge rim light in the post chain (patch 0019, `post_rim`, off by default) |
| `water` | Built 2026-11-26 (patch 0025, off by default): refraction of the scene under each water layer, a Fresnel sheen and sun glints. `water.xvu` is a vertex wave plus one texture. Checked in Trouble Bath by script at the play/ settings. Wishy Washy draws since patch 0026 (it was white: an empty texture stage read as white) and has no water surfaces at all (checked in the game's own water table, 2026-11-26), so Trouble Bath is the level this applies to; hand play not yet |
| `shadow` | Soft edges |
| `level` | Little to gain: its lighting is baked into vertex colours. Texture pack and ambient occlusion do the work here |

Effort: weeks, one shader at a time, each behind a setting.

### 9. Draw distance, fog, level of detail

**Researched 2026-11-25: nothing to fix.** The far plane is about 500 m, past every level. The only distance limits are grass (40 m, grass levels only) and model reflections (15 m with a 5 m fade). Fog is off in the game's own settings (its fog switch is 0), on the console too. A grass-distance setting is possible but can't be checked by script. Details in `docs/bringup.md`.

### 10. Higher-detail models and ray tracing

Still not recommended. 1,019 meshes in the game's own format would need a converter both ways and new art. Ray tracing needs lighting and material data the game doesn't have.

## Order of work

State late on 2026-11-25: 4x resolution, widescreen, the texture pack (whole game), post-processing, HD movies and soft shadows are in the game and on in `play/`. 120 Hz and the rim light are built, off by default in the runtime, and on in `play/` since the user's yes (not yet checked by hand). The water shader is built (patch 0025) and checked by script in Trouble Bath; not yet in play/. Draw distance and fog needed no change. `docs/bringup.md` has the detail.

Update 2026-11-26: the water shader is on in `play/` (Trouble Bath only; Wishy Washy has no water of that kind). The hall's 4x cost was the soft-shadow shader; patch 0030 cut it to a quarter, and the hall now shows 120 at 4x like the levels.

1. 4x resolution (done; hand-play check pending)
2. Widescreen
3. Texture dump, then the upscaling test on one sample sheet (first visible proof)
4. Texture loader, then the full pack level by level
5. Post-processing chain
6. Movies
7. 120 Hz
8. Shader replacements
9. Draw distance and fog

## Downloads this will need

The user has approved downloading free tools. Each will be named again, with its source and size, when it is used.

| Tool | Source | For |
|---|---|---|
| FFmpeg | Homebrew | Decoding and encoding movies |
| chaiNNer | github.com/chaiNNer-org/chaiNNer | Batch texture upscaling |
| Upscaling models | openmodeldb.info | The three candidates above, about 60-70 MB each |
| venhance | Its GitHub repository; needs `uv` from Homebrew | Movie upscaling |
| ComfyUI with SeedVR2 | GitHub; several GB | Only if venhance isn't good enough on live action |
| A GPU texture compressor | To be chosen when the loader is written | Packing the HD textures |

Adobe apps the user already has: Photoshop (texture fixes, colour tables), Illustrator (font and HUD redraw), Lightroom (colour tables), After Effects or Premiere (movie clean-up and encoding, if FFmpeg alone isn't enough).

## Sources

- OpenModelDB model database and FAQ: https://openmodeldb.info/ and https://openmodeldb.info/docs/faq
- 4x PBRify UpscalerV4: https://openmodeldb.info/models/4x-PBRify-UpscalerV4
- 4x RealisticRescaler: https://openmodeldb.info/models/4x-RealisticRescaler
- Local AI upscaling guide (chaiNNer backends): https://insiderllm.com/guides/local-ai-upscaling-guide/
- ComfyUI SeedVR2 video upscaler: https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler
- venhance: https://libraries.io/npm/venhance
- Video2X review (no native Apple Silicon build): https://vanceai.com/video-upscaler/video2x-review/
- Real-ESRGAN releases: https://www.Github.com/xinntao/Real-ESRGAN/releases
- PC Gamer's list of AI upscale mods: https://www.pcgamer.com/AI-upscale-mod-list
- HDcube texture model: https://GitHub.com/Venomalia/HDcube
- AutoCrispy: https://github.com/WalkerMx/AutoCrispy
