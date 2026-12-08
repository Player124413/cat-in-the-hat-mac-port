# Render internals: The Cat in the Hat (Xbox, XDK 5659)

Read-only reverse engineering of how the game renders. It supports graphics-plan.md sections 6 (draw distance), 8 (120 Hz) and 9 (shader replacement).

Conventions:
- **[C]** means confirmed: read directly from code, data, a shader binary, or the tr1 trace.
- **[I]** means inferred: a reasonable reading that has not been proven.
- Addresses are XBE virtual addresses. `sub_XXXXXXXX` is the function starting there.
- The game's own names (from its tweakable registry and leftover source) are left out of this copy; variables are named by what they do and by address. Other names are mine.
- Units are millimetres throughout. [C] Every distance tweakable says "(mm)".
- Scripts are in `tools/analysis/`; each has a usage line at the top. See the last section.

## Summary: what can be changed, where, and the risk

| What | Where | Current value | How to change | Risk |
|---|---|---|---|---|
| Far clip (projection and cull frustum) | float `[0x22074C]` (.data). Read 3x in `sub_000CE120` and 1x in `sub_000CE310` | 500000.0 (500 m). Same for every level: not a tweakable [C] | Patch the float, or override it at runtime in recomp | Low for depth: D24S8 with a near/far ratio of 3333 is fine. Visual gain is probably small, because PVS decides most visibility [I] |
| Near clip | float `[0x220748]` | 150.0 [C] | Same as far clip | Raising it reduces z-fighting. Too high clips the camera into walls |
| Aspect ratio | Immediate `push 0x3FAAAAAB` (4/3) at `0x000CE483` in `sub_000CE310` [C] | 4/3 | Change the immediate | **The cull frustum is built separately** from screen size and FOV in `sub_000CE120`. Widen it too, or chunks at the screen edges are culled [C: separate code path; edge popping I] |
| FOV | float `[0x2C11A0]` (BSS), set by the camera modes. Source data is the field of view in each level's camera table | 55 deg vertical in every camera of every level [C] | Scale it in `sub_000CE120`/`sub_000CE310`, or edit the `*_LV.TXT` | Low |
| Level-geometry visibility | PVS bitset, then sphere-vs-6-plane test. `sub_0009B000` / `sub_0009B350`. Draw-all flag `[0x25EC34]` | n/a | Set `[0x25EC34]` to bypass PVS | **Fixed pools:** 1536 visible chunks and 512 material batches, with overflow silently dropped [C]. 64 deferred transparent materials [C] |
| Grass draw distance | grass draw distance `[0x21C2C8]`, read in `sub_000964B0` | 40000 (40 m) + 1000 margin `[0x21EF6C]`. Same in all 20 levels that set it [C] | Tweakable: edit the `*_LV.TXT` in the WAD, or poke the variable | Grass clump count rises with distance squared. Pool size not checked [I] |
| Fog | fog switch `[0x24D72C]`, fog colour `[0x21C28C..E]`, fog intensity `[0x21C290]` | Off everywhere except the attic level [C] | n/a | **No code reads these variables apart from their tweakable registration** [C for direct references]. Fog appears to be dead [I] |
| Model/anim "reflect distance" | model reflect distance `[0x21C2CC]`, character reflect distance `[0x21C2D4]` | 15000 / 5000 falloff | n/a | Also no direct reads [C]. Probably dead [I] |
| Shadow map | 256x256 D24S8 `[0x25F680]` plus a 256x256 colour surface `[0x25F684]`, created in `sub_000DED40` | 256 | Change the sizes in `sub_000DED40` and the matching viewport | Medium. The shadow texture matrix `[0x25F728]` assumes the 256 viewport [I] |
| Frame step | `sub_000D7D60` forces dt = 1/60 in normal play | 60 Hz lock | Do not change. Interpolate at presentation instead | **High:** the simulation is frame-counted in many places [C] |
| Present | `sub_00134360`: 640x480, refresh 60 (PAL 50), depth 0x2A (D24S8) | | Host-side | n/a |

## Q1. Shaders and constants

### Which shader draws what

| Shader | Handle global | Loader | Vertex decl | Draws |
|---|---|---|---|---|
| level.xvu + level.xpu | VS `0x2634A4`, PS `0x2634B0` | `sub_00105530` | `0x2175F0` | Static level geometry, opaque and transparent [C] |
| shadow.xvu + shadow.xpu | VS `0x2634A8`, PS `0x2634AC` | `sub_00105530` | (same) | Shadow receiver pass: level chunks under casters [C trace] |
| water.xvu | `0x2634B4` | `sub_0010C460` | | Level water surfaces (the deferred list in `sub_001061F0`) [C] |
| model.xvu | `0x263708` | `sub_0011A080` | `0x2176F0` | Rigid models and props (MSB/MSH) [C upload; content I] |
| matrixPaletteSkinning2.xvu + animshadow.xpu | VS `0x25F690` (the skinning shader handle), PS `0x25F69C` | `sub_000DED40` | `0x215648` | Skinned characters. The same VS renders casters into the shadow map [C trace] |
| sprite.xvu | `0x263854` | `sub_0011ED90` | `0x217960` | Billboards and particles, plus the final composite of the scene texture [C trace] |
| filter.xpu | `0x2634C8` | `sub_001110E0` | | 4-tap soften/blur in the composite [C] |
| haze.xpu | `0x263144` | `sub_000FAB70` | | Bump-env heat haze. Uses `D:\Textures\hazen.raw` [C] |
| haze.xvu, bubble.xvu, bubble.xpu | none | none | | **Unused.** Never named in the XBE and never created in the trace [C] |

The XBE also creates three vertex shaders straight from memory, with 136, 12 and 10 instructions. Their callers are `sub_0010C4D0`, `sub_0012B7D0` and `sub_0013B9E0`. They are probably XDK or game helper programs (fixed-function emulation or screen quads). **Not identified** [I].

### How constants are uploaded

Inline XDK `SetVertexShaderConstant` calls look like this:
- `ecx = reg + 0x60`, `edx = &data`.
- Count 1 goes to `sub_0016E360`. More than one goes to `sub_0016E3B0` with the dword count on the stack.
- The dirty byte is written at `0x87 + reg`.

`callctx.py 6 0x16e360 0x16e3b0` lists every site. `SetPixelShaderConstant` is `sub_0016CC40(reg, ptr, count)`.

D3DX helpers [C, matched by signature and use]:

| Function | Helper |
|---|---|
| `sub_0017F3CD` | Transpose |
| `sub_0017FB96` | Multiply |
| `sub_0017F43A` | Inverse |
| `sub_0017F823` | PerspectiveFovLH |

Global matrices [C]:

| Address | Contents |
|---|---|
| `0x2C1100` | ViewProj = View × Proj |
| `0x2C0F80` | View (the copy given to SetTransform(VIEW)) |
| `0x2C1080` | Proj |
| `0x25F728` | Shadow texture matrix (world → shadow-map UV and depth) |
| `0x2D9250` | Shadow light position |

#### Constant table per shader

D3D register numbering is used (`c[-38]` and `c[-37]` are the XDK screen scale and offset, set by the runtime).

**level.xvu.** Uploads: `sub_00105590` (opaque) and `sub_00105BB0` (transparent) per pass, `sub_001099A0` per material, `sub_0010BDC0` per chunk [all C].

| Reg | Contents | Uploaded by |
|---|---|---|
| c0..c3 | transpose(ViewProj `0x2C1100`). Level vertices are already in world space | `sub_00105590` / `sub_00105BB0` |
| c4..c7 | transpose(`0x25F728` shadow matrix). Not read by level.xvu; used by shadow.xvu/model.xvu with the same layout | same |
| c8 | (0, 0.00025, 0, 1) when chunk flag `+0x55 & 0x40` is set | `sub_0010BDC0` |
| c9 | UV scroll (material anim `+0x28` / `+0x4C`) | `sub_001099A0` |
| c15..c18 | transpose(inverse(View `0x2C0F80`)) with translation zeroed: a normal-to-view rotation for the env map | `sub_001099A0` |
| c19 | (0.5, 0.5, 0.5, 0.5) | `sub_001099A0` |
| PS c0 | Material bytes `+0x10..0x13` / 255: environment tint | `sub_001099A0` via `sub_0016CC40(0, ., 1)` |

Textures: stage 0 = diffuse (material `+8`), stage 1 = environment (material `+0xC`) [C].

**shadow.xvu.** Uploaded by `sub_00109EB0` [C].

| Reg | Contents |
|---|---|
| c0..c3 | ViewProj |
| c4..c7 | Shadow matrix `0x25F728` |
| c8 | .x = horizontal distance term, .y = fade scale (see the formula below) |
| c10 | `0x248164`: light/caster position (only .y is read) [I] |

**model.xvu.** Uploaded by `sub_0011A440` (per model) and `sub_0011AC00` (light) [C].

| Reg | Contents |
|---|---|
| c0..c3 | transpose(World × ViewProj). The world matrix is the function argument |
| c4..c7 | transpose(World × `0x25F728`) |
| c8 | Light-distance scale (.y) and alpha (.w), from `sub_0011AC00` |
| c9 | UV scroll |
| c10 | Shadow light position `0x2D9250` |
| c11..c14 | transpose(inverse(World)): brings the light into object space |
| c15..c18 | Env-map normal matrix |
| c19 | 0.5 |

**matrixPaletteSkinning2.xvu.** Uploaded by `sub_000E6590` (scene) and `sub_000E6EE0` (into the shadow map); `sub_000DF600` sets the per-pass constants [C].

| Reg | Contents |
|---|---|
| c[-42..-39] | transpose(ViewProj). For shadow casting, the light's ViewProj instead [I] |
| bones | 3 rows (3x4) per bone at `c[v2*c89.x + c89.z]` |
| c84 | UV scale (.xxzw) |
| c85..c88 | Shadow matrix |
| c89 | .x = bone index stride (3), .z = palette base, .y = light-distance scale, .w = oD1 alpha |
| c91 | Shadow light position `0x2D9250` |
| c92..c95 | Light-to-skin-space matrix |

**water.xvu.** Uploaded by `sub_0010BF10` [C].

| Reg | Contents |
|---|---|
| c0..c5 | Constant block `0x2495A0`: c0 = (0, .5, 1, 2), c1.w = 2π, c2 = sine Taylor coefficients, c4.x = damping, c5.x = frequency scale |
| c6..c9 | WVP |
| c10 | (time, y offset, -, w offset) |
| c11..c16 | Wave block `0x249600`: c11 = wave weights, c12..c15 = wave phase/direction, c16 = displacement direction |

**sprite.xvu.** Uploaded by `sub_0011EDC0` and `sub_001205E0` [C].

| Reg | Contents |
|---|---|
| c0..c3 | Projection (DPH, so a w = 1 input) |
| c4.z | Depth bias |

### Vertex shaders: what each does

The instruction listings are left out of this copy (they are the game's own code); `python3 -I tools/analysis/xvu_disasm.py game/shaders/<name>.xvu` prints them from your own disc. Every shader ends with the XDK viewport epilogue: `oPos.xyz = oPos.xyz * c[-38] * rcp(w) + c[-37]`.

- **level.xvu (13 instructions):** world-space position times the view-projection in c[0..3]; UV plus a scroll in c[9]; the baked vertex colour passed through (the lighting is baked); the normal rotated into view space for the sphere map.
- **model.xvu (26):** the same transform, plus a point light: the light's position moved into object space, the squared distance to it, and a falloff into oD1.
- **shadow.xvu (17):** the shadow receiver. Position as above; the height relative to the light gives a distance fade in oD0; texture coordinates projected through the shadow matrix.
- **matrixPaletteSkinning2.xvu (49):** four-bone skinning. Inputs are the colour, UV, four bone indices, four pre-weighted positions and the weights; each bone adds its rotation times the position plus its translation times the weight, from a palette starting at c[89].
- **water.xvu (40):** the DirectX SDK's sine-wave water pattern: displacement from summed sines, a reflection vector for the environment map.
- **sprite.xvu (10):** position with a depth bias; the screen position is also passed as a second texture coordinate (for haze or refraction lookups) [I].

#### Unused shaders
- **haze.xvu (9):** `oPos = DPH v0, c[0..3]`, `oT0 = v9`, `oT1 = v10`, `oD0 = v3`. Not loaded.
- **bubble.xvu (66):** sine wobble on position (c8.., c11..15), a reflection vector into oT1/oT2. Not loaded. Disassemble it with the script if needed.

### Pixel shaders (decoded with `xpu_decode.py`) [C]

- **level.xpu**
  - Formula: `out.rgb = 2*(v0*t0 + C0*t1)`, `out.a = t0.a`.
  - Inputs: diffuse × baked colour × 2, plus env map × tint (PS c0).
- **animshadow.xpu** (characters)
  - Formula: `out.rgb = 2*(v0*t0) * (v1 + t1)`, `out.a = t0.a`.
  - Inputs: t1 is the shadow-map compare result (0 = shadowed, 1 = lit) and v1 (oD1) is the distance-to-light fade. Shadow darkening fades out as a character moves away from the shadow light.
- **shadow.xpu** (receiver pass)
  - Formula: `out.rgb = t0`, `out.a = (1-t0.b)*(1-v0.b)/2`.
  - Result: a half-strength darkening that is alpha-blended over the level, fading with vertex distance (oD0).
- **filter.xpu**
  - Formula: `out = ((t0+t1)*0.5 + (t2+t3)*0.5)/2`, combiner constants 0x40 (0.25 ×2).
  - Result: a 4-tap box average, used to soften the 640x480 scene texture during the composite.
- **haze.xpu**
  - Setup: t1 is BUMPENVMAP, offset by t0 (hazen.raw).
  - Formula: `out.rgb = v0*t1`, `out.a = v0.a`.
- **bubble.xpu:** unused.

Replacement note for graphics-plan §9 [I]:
- Every real shader is a few lines of arithmetic.
- The 2x modulate in level/animshadow is the Xbox "overbright" convention. A Metal replacement must keep it.
- The shadow compare must behave like NV2A's D24S8 texture compare: projective compare, returning 0 or 1 in all channels.

## Q2. Camera and projection

Per-frame camera, `sub_000CE520` [C]. It calls:
1. `sub_000CE120`: CPU frustum matrices.
2. `sub_00076430`.
3. `sub_000CE310`: the D3D matrices.

**`sub_000CE120`** [C]:
- Gets the screen size from `sub_00134650` (640x480) and halves it (`0x28C3E0` = half-width + c, `0x28A3C4` = half-height + c).
- Focal length: `0x28A3C0 = halfH / tan(FOV/2)`, with FOV = `[0x2C11A0]` deg / 57.2958.
- Builds three glFrustum-style matrices with `sub_000A66C0(l, r, b, t, near, far, focal, out)`:
  - `0x2C0F40`: far = 500000 + 104000 (`[0x214C08]`). Combined later with a 320/240/8388607.5 screen matrix for **CPU projection** of points (sprites, HUD markers) [C code; use I].
  - `0x2C10C0`: plain near 150 / far 500000.
  - `0x2C0E00`: an asymmetric frustum using 120 / 192 (`[0x21E5CC]`/`[0x21E5D0]`). Purpose unknown [I].

**`sub_000CE310`** [C]:
1. `0x2C0CE0` = world→camera `0x2C0CA0` × frustum. `sub_0004E700` extracts **6 cull planes into `0x2C9440`**. A second set from `0x2C0E00` goes to `0x2C1000`.
2. View `0x2C0C60` = `sub_000A39F0(0x2C0CA0)` (the D3D-handed version).
3. `D3DXMatrixPerspectiveFovLH(0x2C1080, fov = [0x2C11A0]/57.2958, aspect = 4/3 (immediate at 0x0CE483), zn = [0x220748] = 150, zf = [0x22074C] = 500000)`.
4. `SetTransform(PROJECTION, 0x2C1080)`. View is copied to `0x2C0F80`, then `SetTransform(VIEW)`.
5. `ViewProj 0x2C1100 = View × Proj`. **This is the matrix every shader uses** (c0..3 for the level, multiplied by World for models and skins).

The per-object combined matrix is built in each draw function: `sub_0011A440` for models, `sub_000E6590` for skins, `sub_0010BF10` for water. Each multiplies its world matrix by `0x2C1100` and transposes [C].

FOV, aspect and planes per level:
- **FOV:** A level's camera entry is 32 bytes, eight floats: follow distances, height, look-at offset and height, **the field of view at +24**, and a lag.
  - Table at `0x21A280`, 256 entries.
  - Every camera in all 29 `*_LV.TXT` files has a field of view of 55 [C].
  - Example: the hub's camera = {2500, 0, 4000, 2000, -2000, -200, 55, 0.09}.
  - Camera-mode functions that read `[0x2C11A0]`: `sub_0009F150`, `sub_0009FC10`, `sub_000A02B0`, `sub_000A05E0`, `sub_000A0E20` [C]. The writer is not found (BSS, written indirectly) [unanswered].
  - Cutscene `.SCR` files contain no FOV [C].
- **Aspect:** fixed 4/3 [C].
- **Near and far:** global constants, the same for every level [C].

Widescreen/FOV changes must touch both `sub_000CE120` (cull planes and CPU projection) and `sub_000CE310` (GPU projection) [C: two independent paths].

## Q3. Draw distance, fog, culling, limits

### Level geometry culling [C]
Per frame, `sub_000CE590` calls `sub_0009B000(level = [0x29E1AC])`. Steps:
1. Clear the visible bits (chunk `+0x55 & 7`).
2. PVS test per node: the bitset row is `[0x29BDBC + [0x25EC3C]*64] + [0x25EC30]*128`, indexed by node word `+0x52` (or `+0x20`). `[0x25EC34]` = draw all (PVS bypass).
3. Sphere-vs-frustum test `sub_0009B350(node, radius = node+0xC, planes 0x2C9440)`. These are the 6 planes from Q2, so **the far plane is 500 m**.
4. `sub_0009B640` marks chunks visible. `sub_0009BEB0` builds the per-frame lists.

Fixed-size pools filled by `sub_0009BEB0`. **On overflow the extra entries are dropped silently** (no error) [C]:

| Pool | Capacity | Address | Counter |
|---|---|---|---|
| Visible chunks | 0x600 = 1536, 12 bytes each | `0x29E1C0` | `0x29BD7C` |
| Material batches | 0x200 = 512, 16 bytes each | `0x29C1A0` | `0x29BD78` |
| Deferred transparent materials | 0x40 = 64 | `0x2633A0` (in `sub_001099A0`) | |

Batch lists by material flag `+0x22`: `&1` → `0x29C18C`, `&2` → `0x29E1A0`, else `0x29C180`. `sub_001061F0` walks them and calls `sub_001099A0` per material, then water `sub_0010BF10` for the deferred list.

Raising draw distance therefore means:
1. Raise `[0x22074C]`. The cull planes and projection both follow.
2. Possibly force `[0x25EC34]` to show past PVS cells.
3. Watch the 1536/512/64 caps; enlarging them means relocating the arrays [I].

The levels are mostly interior rooms (Clock, Bath, Kitchen and so on), so the PVS is the real limit and raising the far plane alone probably changes little [I].

### Fog [C/I]
- Tweakables: fog switch `0x24D72C` (default 0), colour `0x21C28C..E` (116, 116, 128), intensity `0x21C290` (70; 0 is none, 128 the most).
- Per level: 23 TXT files turn fog off. Only the attic level turns it on, with colour 60/60/90 and intensity 90 [C].
- **The only references to these variables are their registrations** (`sub_00169EB0`, `sub_00169EF0`, `sub_00169FB0`) [C]. The renderer never reads them, so fog is not drawn even in ATIC [I].
- The recomp's D3D8 layer does compile fog-capable fixed-function shaders (trace line "multi-texture + lighting + fog"), but nothing in game code enables fog [I].

### Other distance limits
- **Grass:** `sub_000964B0` (called from `sub_000D81A0`) computes each clump's distance along cull plane 0 (`0x2C9440`). If grass bit `+0x55 & 1` is set, it culls when `dist >` the grass draw distance (40000) + 1000; otherwise it does a sphere-frustum test `sub_00096DA0` [C].
- **Reflect distance params:** registered only, no direct reads (dead) [C/I].
- **Character shadow fade:** done in the shaders (oD1 = distance × c89.y), not by culling [C].
- **Particle limits and the number of shadow casters:** **not found**. No `MAX_*PARTICLE*` string or tweakable. Unanswered.

## Q4. Frame timing [C]

- **Main loop** `sub_000A2410`, which runs `while (![0x25ECB4])`:
  1. `sub_000F69E0`
  2. `sub_000ECDD0`
  3. XACT DoWork
  4. `sub_000D7D40`
  5. `sub_000D87E0` (update)
  6. `sub_000CE590` (render)
  7. `sub_000CE110` (present)
- **dt:** `sub_000D87E0` calls `sub_000D7D60`, which advances the clocks via `sub_00078170`:
  - Clocks: `0x2C0B40` (real world [I]) and `0x2C0B60` (virtual world, with elapsed time at `+8`; `sub_0011A440` reads `[0x2C0B68]` for material animation [C read; meaning I]).
  - It measures dt with rdtsc (`sub_00132A40`, `0x1585BA`) and clamps it to [0, 0.05].
  - If `[0x25EB28]` is set, dt = 2/60 [C]. A half-rate or slow mode [I].
  - **If mode `[0x25E910]` is neither 2 nor 4, dt is overwritten with 1/60 (0.0166666675).** So normal play advances exactly 1/60 per rendered frame. Modes 2 and 4 look like replay/attract or capture states [I].
- **Frame-counted code:** the leftover source also has frame-counted logic, for example a menu wobble timer stepped by a fixed amount each frame and a hard-coded 1/60 s particle step [C].
- **Present:**
  - `sub_00134470` does `Swap(0)` then `Clear(0xF3, [0x249A08], 1.0, 0)`.
  - Present parameters, `sub_00134360` (`0x264CD8`): 640x480, back buffer format 7 (X8R8G8B8), 1 back buffer, depth 0x2A (D24S8), refresh 60 (50 on PAL).
  - The Xbox D3D presents on vblank, so each loop iteration is one 60 Hz tick.
- **What breaks above 60 Hz:**
  - Running the loop faster speeds up the whole game: physics, animation, timers and particles. dt is pinned to 1/60, and some code counts frames rather than time.
  - The only safe route is to keep the 60 Hz simulation and **interpolate at presentation**. Capture the camera (`0x2C0CA0`/`0x2C1100`) and per-draw world matrices (the arguments of `sub_0011A440`/`sub_000E6590`, the bone palettes) for frames N-1 and N, then render extra frames from blended matrices.
  - The shadow map: the main passes sample it on stage 1 (trace order: the shadow render comes after the scene draws), so interpolated frames can reuse it.
  - The UV scroll (c9) and water time (c10.x) are per-frame values that would also need blending [I].

## Q5. Lighting and shadows

- **No dynamic per-vertex lighting in any shader** [C]. Lighting is baked vertex colour (oD0 = v3, or v0 for skins) × texture × 2.
- **Per-object tint:** a per-object colour-adjust table (a tweakable) adjusts colours per object [C exists; how it is applied is I].
- **Environment map:** a sphere map driven by the view-space normal, added on stage 1 with PS c0 as the tint (level and model) [C].
- **Light setup:** `sub_000D3BD0(0x2D9220, 0x2D9320)` runs between the level and anim passes. It likely updates the shadow light and positions [I].
- **Shadow casting** (trace + `sub_000DED40` + the leftover source):
  1. Render target: the 256x256 colour surface (`0x25F684`) plus the 256x256 D24S8 texture (`0x25F680`).
  2. Skinned characters are drawn into it with the skinning VS (`sub_000E6EE0`), using the light's matrix in c[-42..-39] [C].
  3. `shadow.xvu`/`shadow.xpu` draw the receiving level chunks with the depth texture on stage 0, blended at half strength and fading with height [C].
  4. Models and characters also sample the same map on stage 1 through c4..7 / c85..88 (`animshadow.xpu`: `* (v1 + t1)`) [C].
  5. There is one shadow light, at `0x2D9250` [C]. The builder of the shadow texture matrix `0x25F728` has **not been traced**; it is only pushed as a pointer by the six users [unanswered].

## Q6. Asset formats

### .BLT: per-level texture bundle [C]
- **Loader:** `sub_000F07F0`. Also `global.blt` via `sub_000907D0`.
- **Header**, 16 bytes:
  - `u32 magic` (low 24 bits = 0x000300)
  - `u32 textureTableOffset`
  - `u32 nameTableOffset`
  - `u16 textureCount`
  - `u16 nameCount`
- **Pixel data:** starts at `align128(16 + 20*(count + nameCount))` (0x1000 in CLOCK.BLT), packed in table order. The tables sit at the end of the file. The gap after the header is junk.
- **Texture entry**, 20 bytes:
  - `u32 dataOffset`
  - `u32 paletteOffset` (0 = none)
  - `u16 w, h`
  - `u16 log2w, log2h`
  - `u16 ?`
  - `u8 D3DFORMAT`
  - `u8 mipLevels-1`
- **How the loader uses it:** calls `XGSetTextureHeader(w, h, levels, 0, fmt, 0, tex, base, pitch = w)` (`sub_0019C404`), plus `XGSetPaletteHeader` (`sub_0019C446`) for P8.
- **Formats:** CLOCK.BLT has 175 textures: 151 P8 (0x0B) with 256-entry D3DCOLOR palettes, and 24 R8G8B8A8 (0x3C, swizzled). Sizes run from 16 to 256, some with 3 mip levels.
- **Name entry**, 20 bytes: `char[16] name, u32 textureIndex`. Only 24 of the 175 have names (particle sprites); level materials refer to textures by index.
- **Extractor:** `tools/analysis/blt.py` already lists and unswizzles to PNG. I checked it visually on CLOCK.BLT textures 0, 8 and 40 (particle swirl, gradient, grass), and they decode correctly. **A full extractor is a day's work or less**: add mips and batch export. Re-import for upscaling needs the same layout written back, with the palette or a switch to 32-bit.

### .R24: full-screen picture [C]
- **Files:** `loadscr.r24`, `XBOX_legal.r24`, `gallery%.2d.r24`. Loaded by `sub_000DB290` and `sub_0013F870`.
- **Header**, 128 bytes: `u32 ?` (0x1300), `u32 dataOffset = 0x80`, `u16 w, u16 h`, then zeros.
- **Pixels:** linear `D3DFMT_LIN_X8R8G8B8` (0x1E), pitch = w*4.
- **Example:** LOADSCR.R24 is 640x512, 1310848 bytes = 128 + 640*512*4.
- **Extractor:** trivial, an hour.

### .PAK: level geometry pack
- **Loader:** `sub_000B4090`, which appends ".PAK" to the level name.
- **Format:**
  - Magic `0x03F000` in the low 24 bits [C].
  - The whole file is loaded and its internal offsets are turned into pointers in place [C].
  - Contains an array of 0x28-byte records whose count is at `+4` [C].
  - Holds the level chunks, nodes, PVS and materials that the culler walks [I].
- **Extractor:** not started. A mesh extractor is a **week-scale** job [I]: the chunk/material/vertex layouts must be mapped from `sub_0009B000`, `sub_0009BEB0`, `sub_001099A0` and `sub_0010BDC0`.

### Other WAD contents
These are listed with `wad.py`, but not analysed:
- MSB/MSH: model mesh and header.
- MIH.
- PCM audio.
- LDF: localised text.
- SCR: cutscene scripts.
- `*_LV.TXT`: plain-text tweakable overrides, 29 files.

## What is not answered
- The three in-memory vertex shaders (136, 12 and 10 instructions).
- The writer of FOV `[0x2C11A0]`.
- The builder of shadow matrix `0x25F728`.
- The purpose of the `0x2C0E00` (120/192) frustum.
- Particle and emitter limits, and the shadow-caster count.
- The PAK internal layout (Q6 PAK).
- Exactly how the per-object colour-adjust table is applied.
- What `sub_00076430` (camera) does.
- The full constants written by `sub_0011AC00` and `sub_000DF600`: I read only the register numbers.

## Scripts (`tools/analysis/`)
All are read-only and run with `python3 -I`.

| Script | Usage | Purpose |
|---|---|---|
| `xvu_disasm.py` | `xvu_disasm.py game/shaders/*.xvu` | NV2A vertex shader disassembler (D3D register numbering) |
| `xpu_decode.py` | `xpu_decode.py game/shaders/*.xpu` | D3DPIXELSHADERDEF to combiner formulas |
| `xq.py` | `xq.py refs\|func\|callers\|range <addr>` | Query the existing disasm/xrefs (cached in `$TMPDIR/cith_xq_cache.pkl`) |
| `callctx.py` | `callctx.py <N> <addr>...` | Call sites with the N preceding instructions (e.g. constant uploads) |
| `params.py` | `params.py [filter]` | Every tweakable: name, address, type, initial value, description |
| `xbe_read.py` | `xbe_read.py f\|i\|u\|h\|s <addr> [n]` | Read initial data from the XBE |
| `wad.py` | `wad.py list\|get\|dump ...` | List or extract WAD entries (uses the .inf index) |
| `blt.py` | `blt.py list <BLT>`; `blt.py png <BLT> <i> <out.png>` | BLT texture lister and unswizzling PNG exporter |
