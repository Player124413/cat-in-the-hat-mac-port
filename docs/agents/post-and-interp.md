# Post-processing chain and 120 Hz interpolation: design

**Part A is built (2026-11-25): `patches/0008-post-processing-chain.patch`; section 2.0 says what was built, how it was verified and how it differs from the design below.** The interpolation drafts (Part B, `patches/drafts/interp/`) are still unbuilt; `interp-after-post.diff` still applies cleanly (`patch --dry-run`) to the tree with 0008 in it.

Written 2026-11-24 by the post/interp design agent. **Everything under `patches/drafts/post/` and `patches/drafts/interp/` was UNBUILT AND UNTESTED when written.** Nothing was compiled, applied to the tree or run. No HLSL compiler is installed on this machine, so the shaders were checked by reading only. **Updated 2026-11-25:** re-based on the tree as it is now, with the widescreen agent's patch 0006 in it, and corrected against `docs/agents/render-internals.md` (section 1.6 lists what changed). Every draft diff was regenerated from copies of the current files and checked with `patch --dry-run`. Each combined diff applies cleanly on its own, and the post diff followed by `interp/interp-after-post.diff` gives the same files as applying both by hand. Other agents still edit `d3d8_device.c`, `d3d8_vsh.c` and `hle_d3d8.c`, so expect offsets.

Where the code disagreed with the brief, the code wins. Those places are marked **[code wins]**.

## Contents

1. Facts this rests on
2. Part A: the post-processing chain
3. Part B: 120 Hz interpolation
4. Open questions for the builder
5. Risks
6. Integration checklist, in order
7. Test plans
8. Files
9. Sources

---

## 1. Facts this rests on

### Frame structure

Read from the swap traces of the front end (traces tr1 and tr2, swap 960; f007 shows the 3D house, the Cat, and 2D menu text). Each frame does the following, in order:

1. Clears the back buffer.
2. Calls `SetRenderTarget` to the title's own 640x480 render-target texture. This is format 0x12, one level, `host_scale` 4, so 2560x1920 at 4x. It uses the device depth as its depth.
3. Clears colour only.
4. Draws about 158 scene draws.
5. Draws a shadow pass. This goes into a 256x256 target with its own depth texture: clear, then 5 draws with the skinning program.
6. Goes back to the scene texture with the device depth. Draws the shadow receivers (`shadow.xvu`) and one sprite batch (`sprite.xvu`).
7. Calls `SetRenderTarget(NULL)`, which is the back buffer. Draws the scene texture twice through `sprite.xvu`: once as the composite and once as the soften.
8. Draws the 2D text: stage 0 is the font, and stage 1 is the scene texture left bound from before.
9. Swaps.

The hub and the levels were not traced. The builder must check them (section 6, step 1).

### Depth

Depth is created as `D24_UNORM_S8_UINT`, which is D32S8 on MoltenVK. It is sampleable through `d3d8_GetDepthSampledView()`.

The host undoes the XDK's screen-space transform. So what is stored is `d = MinZ + (MaxZ - MinZ) * z_clip / w_clip`. Here `(MaxZ - MinZ) * zs` is in host `c[58].z` (Xbox `c[-38]`), `MinZ * zs` is in `c[59].z` (Xbox `c[-37]`), and `zs` is the Z scale, which `d3d8_vsh_get_screenspace` hands back as `scale[2]`.

### Vertex programs

Each program projects through one 4-register matrix, but the programs keep it in different registers and **put different things in it**. Host index = Xbox index + 96. The "Holds" column is from `render-internals.md` Q1.

| Program | Register | Holds |
|---|---|---|
| level, shadow (receivers) | c96 (Xbox `c[0]`) | ViewProj. Level vertices are already in world space |
| model | c96 | World × ViewProj |
| sprite | c96 | ViewProj for particles (DPH); an orthographic matrix for the final composite of the scene texture |
| water | c102 (Xbox `c[6]`) | World × ViewProj |
| skinned characters | c54 (Xbox `c[-42]`) | **ViewProj only.** The character's place in the world is in its bones. For the shadow casters, the light's matrix |
| bubble | c108 (Xbox `c[12]`) | Declared, but `bubble.xvu` and `haze.xvu` are never loaded |

- Bubble's Xbox `c[0..3]` are scalar polynomial constants, not a matrix. It does not matter: the program is unused.
- Skinning (`matrixPaletteSkinning2`) indexes bones as `a0 = v2 * c[89].x + c[89].z`, with 3-register affine bones at `c[a0..a0+2]`.
- **[code wins]** The brief's "bones from c[84] up" is wrong. `c[84]` is a texcoord scale, and the palette base is `c[89].z` at run time.

### What the code already does

**[code wins]** The title already declares all four registers as projection registers: `titles/catinthehat/CMakeLists.txt:190`, `recomp_title_widescreen(HOR_PLUS REGISTER 96 102 108 54)`. From that, `d3d8_vsh.c` records per program the register its oPos is written from (`VshCacheEntry.proj_reg`, around line 1260, keyed by microcode hash). So the per-program matrix-register table the brief asks for already exists. The only thing missing was an accessor for the bound program's value. That is the new `d3d8_vsh_bound_proj_reg()`, shared by both drafts.

**Both drafts depend on patch 0006.** Choosing `proj_reg` from the instruction that writes `oPos.x` is the widescreen agent's change (`patches/0006-widescreen-projection-register-and-wide-frames.patch`, in the tree now). Before it, the rule was "the main register if the program reads it at all", and water and skinning, which read c96 for something else, reported c96. With that older rule the post draft would read a skinned draw's camera from a bone, and the interp draft would blend the wrong four registers.

**[code wins]** Interpolation is not gated to Windows. The header comment saying "Windows only" in `hle_d3d8_interp.c` is stale. `hle_d3d8_interp_init` has no platform guard, and it reads `RECOMP_FRAME_INTERP` / `frame_interp`. Its debug switches are:
- `RECOMP_INTERP_DUMP` and `RECOMP_INTERP_DUMP_FROM` (not `RECOMP_HLE_D3D8_DUMP_EVERY`)
- `RECOMP_INTERP_ACCOUNT=<from>-<to>`
- `RECOMP_INTERP_DEBUG`
- `RECOMP_INTERP_FILL=0`

### Camera, units and timing (from `render-internals.md`)

- Units are millimetres. Near is 150 and far is 500000 in every level (floats at `0x220748` and `0x22074C`). FOV is 55° vertical in every camera; aspect is 4/3 before Hor+.
- The projection is `D3DXMatrixPerspectiveFovLH`, built in `sub_000CE310`, and ViewProj is at `0x2C1100`. That is the shape section 2.4 reconstructs, so the `[POST] camera:` log line must read near 150 and far 500000, with `P11 = 1/tan(27.5°) = 1.921`. Anything else means the wrong draw was taken as the camera.
- The game claims Hor+ (`xbox_D3D8ClaimHorPlus` in `titles/catinthehat/src/recomp_manual.c`) and widens its own projection, so the uploaded registers are what is drawn. The probe still multiplies by `d3d8_vsh_hor_plus_for_draw()`, which is 1 here, for titles where the runtime widens at upload.
- `dt` is forced to exactly 1/60 in normal play (`sub_000D7D60`), and some code counts frames. 120 Hz must come from interpolation at present, never from running the loop faster.
- `filter.xpu` is the soften: a 4-tap box average of the scene texture during the composite. The composite and the particles share `sprite.xvu`.
- The shadow map is 256x256 D24S8 plus a 256x256 colour target. The scene-target test (scene-sized, device depth) excludes it.

### What changed on 2026-11-25

| Change | Why | Where |
|---|---|---|
| All diffs regenerated against the current tree | Patch 0006 and other edits since 2026-11-24. Nothing conflicted; only offsets moved | every `.diff` |
| Auto AO radius: 5 × near, at most 1% of far (750 mm here), was 1.5% of far, at least 8 × near (7500 mm) | Far is 500 m in every level, so it says nothing about room size. 7.5 m was larger than a room | `d3d8_post.c` `camera_radius` |
| The camera probe applies the runtime's Hor+ factor | Correct for titles the runtime widens at upload; 1 here | `post_note_draw` in `d3d8_device.post.diff` |
| Skinned draws held at frame N in wvp mode (`interp_skinned = hold`) | c54 is ViewProj only, so the earlier claim that characters "move smoothly through c54" was wrong (section 3.2) | `hle_d3d8_interp.wvp.diff`, `d3d8_vsh_bound_const_indexed` |
| `interp/interp-after-post.diff` added | Both drafts add `d3d8_vsh_bound_proj_reg`, so the second of two plain diffs would fail on it | `patches/drafts/interp/` |

### RHI constraints

- No compute shaders.
- Pixel-stage resources only in t0-t3, t8-t10 and s0-s3, s8-s10. A shader that names another slot gets no pipeline, and its draws are skipped silently (`rhi_vulkan.c` around line 1487).
- A view of the bound render target reads as a dummy.
- `rhi_image_copy` copies a bound target (the feedback path does exactly this at `d3d8_device.c` around line 1912).
- Per-draw state is re-sent on every draw: shaders, blend, depth and raster states, layout, topology. Vertex buffers and stage textures are not re-sent, so a pass must leave them alone or rebind them.

---

## 2. Part A: the post-processing chain

### 2.0 As built (2026-11-25, the builder)

**Where.** `patches/0008-post-processing-chain.patch` (a/ b/ paths relative to `recompose`, `git -C recompose apply`). It adds `src/d3d/d3d8_post.{c,h,hlsl}` and `d3d8_post_hlsl.h`, and changes `d3d8_device.c`, `d3d8_display.c`, `d3d8_vsh.{c,h}`, `src/d3d/CMakeLists.txt` and `src/config/recomp_config.{c,h}`. The patch was checked by `git apply` onto a copy of the pre-change files (`patches/drafts/post/pre-0008/`), which reproduced the tree byte for byte. Tools in `tools/post/`: `gen_hlsl_header.py` (regenerates `d3d8_post_hlsl.h`), `dxc_check.sh` (compiles every pass, all 31 apply variants and the debug views with the runtime's DXC arguments), `make_patch.sh`, `make_cube.py` (identity or warm test LUTs), `pairs.sh` (before/after sheets).

**Differences from the design below.**
1. **The hub draws its 3D straight into the back buffer** (Q1). Captures (`replay --list-draws`) show the front end and the clock level use a scene texture and then the back buffer, as designed, but the hub draws all 3D into the back buffer between per-character shadow-map passes (256x256 at 4x). The `SetRenderTarget(NULL)` hook never fires there. Added a second hook: a 3D draw with the device depth into the back buffer marks it, and the chain runs in place at the first 2D draw onto the back buffer (a screen-space draw, or fixed-function through a projection with a w column of 0,0,0,x), or at present if none follows. 3D drawn after that (the dialogue portrait of the fish) is left alone. The draw's own state is then re-sent (`post_redo_state`: stage textures, shaders, layout, states, and the UP draw's 2D placement).
2. **Depth linearisation sky test was wrong.** `d = a + b/z` here has a > 1 and b < 0, so `d - a` is always negative; the draft took every pixel as sky (AO white everywhere). Now z = b/(d - a), sky when d >= 0.999999 or z is not positive. The camera reads near 150, far 500014-500104, P00 1.0806, P11 1.9210 (32 of 32 draws agree) in the front end, hub and clock level.
3. **Bloom thresholds on luminance, not the largest channel**, and is added as a screen (a + b - ab) in linear light, so saturated candy reds and greens do not glow like white and no channel is pushed past 1.
4. **CAS taps** can be spread with `RECOMP_POST_SHARPEN_RADIUS` (testing only, default 1). Measured in replay, CAS at radius 1 survives the title's 4-tap soften well (high-frequency energy in the final frame 0.61 -> 1.07 at 0.4), so radius 1 stays the default. Q2 (does `post_soften` reach `filter.xpu`) is not answered; the soften is left as it is.
5. **AO is skipped when the depth image's size differs from the scene's** (logged once), not just assumed equal.
6. Testing switches (environment only): `RECOMP_POST_DEBUG=ao|bloom|depth` (depth: log view distance, red with the raw depth in green where it reads as sky) and `RECOMP_POST_REPEAT=n` (runs the chain n times a frame, up to 1000, for timing).

**Settings** are as in 2.5, read from the environment and then the per-title conf. All default off; the first launch writes the `post_*` and `resolve_filter` lines (with their comments) into the user's conf. Recommended: `post_ao = 1`, `post_ao_strength = 0.6`, `post_bloom = 1` (0.06 over 0.8; 0.08-0.12 for a visible glow), `post_sharpen = 0.4`, `resolve_filter = sharp`, grade neutral (no LUT, 1/1/1).

**Verified, and how.**
- *Everything off is unchanged:* the pre-change and new replay tools give byte-identical frames (`cmp`) for hub captures f_02400 and f_04200; with all off `post_note_draw` returns at once and `d3d8_post_present` returns the scene view. Only change with everything off: the conf gets the new lines.
- *Identity LUT:* replay of the clock level with `identity.cube` (33^3) is byte-identical to off (max difference 0). `warm.cube` visibly tints.
- *Live runs* (`tools/run.sh`, full 178 s route, shots every 5 s; logs `runs/<tag>.err`): pp2off, pp3ao, pp4bloom (old bloom), pp5aodbg (AO debug view), pp6bloom, pp7cas, pp8grade (warm LUT, saturation 1.1, scope all, resolve sharp), pp9all (recommended preset) at scale 4, widescreen, aniso 16 with the HD pack; pp10s1 (preset at scale 1, 4:3, no pack); pp11final (preset plus identity LUT on the final build, 100 s). No crashes, no skipped draws, no black frames beyond the boot frame every run has, front end, hub and clock level all reached. 2D untouched: the menu text pixels in the front end differ by mean 0.06-0.13 (max 8, glyph edges over a changed background) with scene effects on, against 9.9 with the grade at scope `all`, as intended.
- *AO:* debug view live (pp5aodbg) shows contact shadow under characters, on stairs, in corners; no dark rim on the far side of the Cat or the characters, sky and far geometry white. Replay of hub captures shows speckle on alpha-tested panels and characters, but that is the replay's garbled hub textures (alpha), not the game: live is clean. Translucent bubbles in the clock level get a faint outline.
- *Cost* at 4x widescreen, by replaying a capture 5 times with the chain run 300 times a frame (GPU plus encode, an upper bound): AO 0.83-0.88 ms, bloom 0.47-0.49, CAS 0.32-0.34, LUT 0.09-0.16, saturation 0.08-0.10, all four together 1.39-1.51 ms (clock level f_07350, hub f_04200). Live, the preset leaves 60 fps untouched: flip-gate wait 14.3 ms a frame and rest of frame 2.4 ms in pp2off and pp9all alike (8,900 frames each).
- *Memory* at 4x (2560x1920), from the allocations: scene copy 18.75 MiB (shared), AO 7.0 MiB (R32F half + 2 x R8 half), bloom 6.2 MiB (R11G11B10, 5 levels), LUT 0.27 MiB: 32.3 MiB with everything on, plus 18.75 MiB for scope `all`. Scale 1 is 1/16 of that.

**Not verified.** Windows/D3D11 (FXC) build of the shaders; movies with scope `all` (the route has the logo movies only); `resolve_filter = sharp` fullscreen (only windowed, ratio about 1.5); interpolation with the chain (Part B unbuilt); a W-buffered scene draw (Q5; none seen); the Metal backend; frames are matched by schedule, not identical moments (shots at the same 5 s tick; characters, dialogue text and the clock-level camera can differ).

**Images.** `hd-pack/compare/post/<effect>/` (ao, aodebug, bloom, cas, grade, all, scale1-all): `fNNN_off.png`, `fNNN_on.png` and `sheet.png` (rows f009 front end, f018 hub, f029 and f034 clock level). `scale1-all` pairs the scale-1 4:3 run with the scale-4 widescreen baseline, so it shows function, not a like-for-like difference.

### 2.1 Hook points

| Effect | Where | Why |
|---|---|---|
| AO, bloom, CAS, and the grade at its default scope | **Before the composite**: in `dev_SetRenderTarget`, when the title leaves the scene-sized texture that received 3D draws (with the device depth) for the back buffer (`rt == NULL`) | At that moment every 3D draw is in the texture and the device depth is still the scene's. Nothing 2D has been drawn yet, because the HUD and text come after, onto the back buffer, so it is not blurred, bloomed or occluded. The shadow detour (a smaller target) does not trigger it. Interpolation replays `SetRenderTarget`, so in-between frames are processed too, at no extra cost in code. |
| Grade with `post_grade_scope = all` | **At present**, before `d3d8_display_resolve`, into a separate graded copy that the resolve reads | Covers movies, menus and the HUD. Grading a copy rather than in place means presenting the same frame again (`xbox_D3D8Represent`, the gate's idle re-presents) grades it once, not twice, and leaves screenshots and readbacks of the frame ungraded. |
| Sharper resolve (`resolve_filter = sharp`) | **At present**, inside the resolve | Only matters at one tap (window about the frame's size). |
| Nothing | **At the composite** | The composite is the title's own `sprite.xvu` draw. Rewriting it would mean recognising the title's quad. The point just before it gives the same result without that. |

The condition, in the draft:
- `post_note_draw()`, called after `d3d8_states_apply()` in all four draw entry points, marks `g_post_scene_rt` when the current target is scene-sized, the depth is the device's own, and the draw is not screen-space 2D.
- `dev_SetRenderTarget(NULL, …)` with `g_cur_rt == g_post_scene_rt` runs `d3d8_post_scene` once and clears the mark.
- `present_scene` clears it as well.

Screens with no 3D (logos, movies, loading screens, the gate re-presenting) never mark it, so they cost nothing.

The chain disturbs stage textures t0-t2. `dev_SetRenderTarget` calls `rebind_stage_srvs` straight after, so the title's textures are back before its next draw. The grade at present touches only t9 and t10.

### 2.2 The soften pass and the `rendered` texture path

`soften_pass` (`d3d8_device.c` around line 2060) acts only in `DrawPrimitiveUP`, and only on a stage-0 texture marked `screen_copy`. The Cat's composite and soften read the title's render-target texture, which is not a screen copy. So, by reading the code, **`post_soften` probably does nothing for this game.** The soften is then drawn at the console's offset: one guest pixel, or 4 host pixels at 4x, which is a visible smear. `render-internals.md` confirms what it is: `filter.xpu`, a 4-tap box average, `((t0+t1)/2 + (t2+t3)/2)/2`, applied during the composite.

This matters for CAS, because the soften is drawn after it. I did not change it; it belongs to whoever owns the soften code. The suggested fix is to extend the soften detection to a scene-sized render-target texture drawn to the back buffer a second time with blending. That is open question Q2.

The "rendered" path, a title that draws its 3D straight into the back buffer, is not hooked. By present time the 2D is already in the frame, so it is not safe to process the scene there. Only the grade (scope `all`) applies to such titles.

### 2.3 Passes, formats and memory at 4x

Scene: 2560x1920. Half resolution: 1280x960.

| Pass | In | Out | Format | Memory |
|---|---|---|---|---|
| copy | title's scene texture | S | the title's format (B8G8R8A8 expected) | 19.7 MB |
| linearize | device depth (full) | Z, half: nearest of each 2x2 | R32_FLOAT | 4.9 MB |
| GTAO | Z | O, half | R8_UNORM | 1.2 MB |
| AO blur | O, Z | O2, half: 4x4 depth-aware | R8_UNORM | 1.2 MB |
| bloom prefilter | S | B0, half: Karis-weighted, soft knee | R11G11B10_FLOAT (RGBA16F if refused) | 4.9 MB |
| bloom down x4 | B(k) | B(k+1), down to 80x60: 13-tap | same | about 1.6 MB |
| bloom up x4 | B(k+1) | B(k), added: 3x3 tent | same | (same images) |
| apply | S, O2, Z, depth, B0, LUT | the title's texture | | |
| grade (scope `all`) | scene image | G | scene format | 19.7 MB |
| LUT | .cube | 3D image, N up to 65 | RGBA16_UNORM | 0.29 MB at 33³ |

That is about 34 MB with everything on at the scene, plus 20 MB if the grade covers everything. Everything is made lazily, only for what is switched on, and only at the size in use.

Rough cost: about 150 MB of memory traffic a frame, plus about 30 depth taps per half-resolution pixel. On the M5 Pro that is likely 0.5-1 ms. This has not been measured. Current logs time only the CPU, so use a Metal System Trace (`xctrace`).

### 2.4 Each effect

**Ambient occlusion (GTAO; Jimenez et al. 2016).**

The pass:
- Runs at half resolution from the linearized depth.
- Takes 2 slices, each with 6 steps on each side.
- Reconstructs normals from depth, taking each axis from the side whose depth is closer, so edges don't bend them.
- Integrates the cosine-weighted arc between the horizons (eq. 10).
- Uses the multi-bounce fit, with the scene colour as albedo, so bright cartoon colours don't go grey.

Cartoon-friendly, with no halos:
- The linearize step keeps the *nearest* depth of each 2x2, so a far surface never borrows a silhouette's occlusion.
- Distance falloff: full weight up to 40% short of the radius, none at the radius. A sample beyond the radius, such as a foreground object in front of a wall, leaves the horizon where it was. That is what removes the halo.
- The blur and the upsample both reject neighbours whose depth differs by more than 6%.
- The strength defaults to 0.5, applied as `lerp(1, ao, strength)`.

Stable without temporal accumulation: the noise is a fixed 4x4 Bayer pattern for both the slice angle and the step jitter. Each 4x4 block holds all 16 values, and the blur is exactly 4x4, so the pattern averages out completely and the result does not change from frame to frame. There is no history buffer, and none of the ghosting one would bring. The cost is that the effective sample count is 16 times what one pixel takes, so the result is smooth rather than detailed, which suits a cartoon look.

Working in linear light: AO multiplies `pow(c, 2.2)` and the result is re-encoded, because the scene is stored display-encoded.

**View-space reconstruction from D24S8 with no separate projection.** This is in `d3d8_post_note_camera`. Each perspective draw into the scene hands over the four registers its program writes oPos from (`d3d8_vsh_bound_proj_reg()`), plus `c58.z`, `c59.z` and `zs`.

In column form `M = P X`, where X is the affine world-view and P is the D3DX left-handed perspective, transposed:

```
P = | P00  0   Pxz  0 |      row w of M = row z of X
    | 0    P11 Pyz  0 |      row z of M = A * (row w of M) + (0, 0, 0, B)
    | 0    0   A    B |
    | 0    0   1    0 |
```

- `A = dot(Mz.xyz, Mw.xyz) / |Mw.xyz|²` and `B = Mz.w - A * Mw.w`. These are exact for any world matrix. The residual of `Mz.xyz - A * Mw.xyz` confirms the projection has this shape.
- Near is `-B/A` and far is `B/(1-A)`.
- `Pxz = dot(Mx.xyz, Mw.xyz) / |Mw|²` and `P00 = |Mx.xyz - Pxz * Mw.xyz| / |Mw.xyz|`. `P11` and `Pyz` are found the same way from `My`. These assume a world matrix with uniform scale. The level, drawn with an identity world, has one, and the frame's camera is taken as the `(A, B, P11)` that most draws agree on.
- Depth: `d = m0 + m1 * (A + B/z)`, where `m1 = c58.z/zs` and `m0 = c59.z/zs`. So view `z = lin_b / (d - lin_a)`, with `lin_a = m0 + m1*A` and `lin_b = m1*B`.
- View position: `x = (ndc.x - Pxz) * z / P00` and `y = (ndc.y - Pyz) * z / P11`.

Hor+ is in the uploaded matrix already: the title claims the factor and patches its own projection. `post_note_draw` still multiplies the x row by `d3d8_vsh_hor_plus_for_draw()` (1 when claimed), so a title widened by the runtime at upload gets the right `P00`. `RECOMP_CAMERA_ZOOM`, which scales the x and y rows at upload, is not followed; with a zoom other than 1, AO would be slightly too wide. The camera log line `[POST] camera: near … far …` is printed whenever the camera changes. For this game it must read near 150 and far 500000 (section 1).

The radius is in view units, which are millimetres here: `post_ao_radius`. At 0 (auto) it is 5 times the near plane, at most 1% of the far plane: **750 mm in every level**. The far plane is a fixed 500 m everywhere, so it is no guide to a room's size. The near plane is set for how close the camera comes, and the follow camera sits about 4 m behind the Cat (the hub camera's distance, 4000). Read 750 mm as a starting point, to tune by eye (Q4).

**Bloom.** This follows the Call of Duty: Advanced Warfare scheme (Jimenez 2014):
- Karis-weighted 4-tap prefilter with a soft-knee threshold.
- 13-tap downsamples to 1/32.
- 3x3 tent upsamples, each added into the level above.
- It works in linear light, and the threshold is given display-encoded (0.8 means 0.8 on screen).

Mild by default: strength 0.06, normalised by the level count. The scene is 8-bit, so only near-white areas bloom, which is the intent.

**Colour grade.** The order is: 3D LUT, then saturation (about Rec.709 luma), then contrast (about 0.5), then gamma (`pow(c, 1/gamma)`, so above 1 is brighter). The LUT is sampled with `uvw = c * (N-1)/N + 0.5/N`.

The `.cube` reader handles the Adobe 1.0 layout:
- `TITLE`, `LUT_3D_SIZE N` (2 to 65), and `DOMAIN_MIN` / `DOMAIN_MAX`.
- Red changes fastest, so the image is x = R, y = G, z = B.
- `LUT_1D_SIZE` is refused.
- Unknown keywords are ignored.

LUTs are taken as display-referred, gamma-encoded in and out, as Resolve's Rec.709 LUTs are. A path that is not found is also tried under `game_dir`.

**Sharpening: CAS, before the resolve, at scene scale.** I chose the AMD FidelityFX CAS sharpen-only form over RCAS. RCAS is designed to follow FSR upscaling, and there is no upscale here. The reasons for placing it before the resolve:
1. The HUD and text are not sharpened: they are drawn after.
2. Fullscreen on the 3024x1964 panel at 4x, the resolve ratio is 1920/1964 ≈ 0.98, which is one tap. So scene scale and display scale are the same and CAS acts at full strength.
3. In a smaller window, the 2x2 or larger box downsample averages most of it away. That is mild and harmless, and it partly offsets the box filter's softness.
4. After the resolve, it would have to read the swap-chain image it writes, which needs another full copy, and it would sharpen the HUD.

It runs first in the apply pass, on the raw scene, so the AO's residual noise and the bloom are not sharpened.

The catch is the title's soften, which is drawn after it and partly undoes it (section 2.2).

**Better downsample (optional; `d3d8_display.resolve_filter.diff`).** With `resolve_filter = sharp`, the one-tap case (the window about the scene's size) uses a 9-tap bilinear-optimised Catmull-Rom instead of a single bilinear tap. At ratio 0.98 a single bilinear tap is a slight blur of its own. Integer ratios (2x2, 4x4 box) are already a correct area filter and are left alone. For non-integer ratios between about 1.3 and 2.5, a Lanczos-2 weighted downsample would beat the box, but that is not drafted.

**HDR/EDR on macOS (researched; recommend deferring).** It is possible through MoltenVK:
- Choosing `VK_COLOR_SPACE_EXTENDED_SRGB_LINEAR_EXT` with an RGBA16F swap chain (`VK_EXT_swapchain_colorspace`) makes MoltenVK set the `CAMetalLayer`'s `wantsExtendedDynamicRangeContent` on macOS (issue #2759).

It is not cheap:
- `rhi_vulkan.c` (around line 858) fixes the swap chain at R8G8B8A8_UNORM / SRGB_NONLINEAR.
- The resolve would have to output linear scRGB, scaled to paper white.
- The overlay, touch controls and UI hook all draw assuming UNORM sRGB and would each need converting.

The gain for a 2003 SDR game would be bloom highlights above paper white, or an inverse tone map. That is not worth it before everything above is in.

### 2.5 Settings

The draft `d3d8_post.c` reads these itself through `recomp_config_*`: the environment first, then the settings file. `recomp_config.post.diff` adds them to `RecompSettings`, the defaults, the parser, `k_written_keys` and the written file, with `[RECOMP_*]` comments, for the launcher. The launcher's own UI (`src/launcher/launcher.c`) is not drafted.

| Key | Env | Default | Range |
|---|---|---|---|
| `post_ao` | `RECOMP_POST_AO` | 0 | 0/1 |
| `post_ao_strength` | `RECOMP_POST_AO_STRENGTH` | 0.5 | 0-1 |
| `post_ao_radius` | `RECOMP_POST_AO_RADIUS` | 0 (auto: 750 mm here) | >0, view units (mm here) |
| `post_bloom` | `RECOMP_POST_BLOOM` | 0 | 0/1 |
| `post_bloom_strength` | `RECOMP_POST_BLOOM_STRENGTH` | 0.06 | 0-1 |
| `post_bloom_threshold` | `RECOMP_POST_BLOOM_THRESHOLD` | 0.8 | 0-1 |
| `post_lut` | `RECOMP_POST_LUT` | off | path to a .cube |
| `post_lut_strength` | `RECOMP_POST_LUT_STRENGTH` | 1.0 | 0-1 |
| `post_grade_scope` | `RECOMP_POST_GRADE_SCOPE` | scene | scene / all |
| `post_saturation` | `RECOMP_POST_SATURATION` | 1.0 | 0-2 |
| `post_contrast` | `RECOMP_POST_CONTRAST` | 1.0 | 0.5-1.5 |
| `post_gamma` | `RECOMP_POST_GAMMA` | 1.0 | 0.5-2 |
| `post_sharpen` | `RECOMP_POST_SHARPEN` | 0 (off) | 0-1 |
| `resolve_filter` | `RECOMP_RESOLVE_FILTER` | box | box / sharp |
| `interp_wvp` | `RECOMP_INTERP_WVP` | on | on / off |
| `interp_skinned` | `RECOMP_INTERP_SKINNED` | hold | hold / camera |

Everything is off by default, so out of the box the picture is the console's. A suggested starting preset to try: `post_ao = 1`, `post_ao_strength = 0.4`, `post_bloom = 1`, `post_sharpen = 0.4`, `resolve_filter = sharp`.

`interp_wvp` and `interp_skinned` are read by the interpolation draft only, and are not in the settings diff. Add them there if they stay.

---

## 3. Part B: 120 Hz interpolation

### 3.1 What the current code does for this game

**[code wins]** The brief expected "every frame held as no 3D". That is not what happens. For this game `g_proj` is 96: the title declares no interpolation registers, so the default is `d3d8_vsh_hor_plus_reg()`, which is 96. Every 3D program reads a declared projection register, so `uses_proj` is true and frames do count as 3D and get matched. What goes wrong is the blend:

1. **The w-row gate almost never passes.** The projection slot (c96..99) holds a *combined* matrix. Its w row is X's z row: `R_z` and `t_z` of the world-view. That changes whenever the camera turns or moves, or the object moves in depth. `set_draw_registers` blends term by term only when the two frames' w rows are byte-identical, so nearly every draw is drawn with frame N's matrix.

   The in-between frame is then mostly N itself, shown half a period early. That brings no smoothness: the motion still steps at 60 Hz, and the doubled frame is merely shifted.

2. **Mixed motion when the gate does pass.** Static draws whose w row didn't change (a camera moving only sideways, or an object moving parallel to the image plane) get blended while their neighbours don't, so some things move at 120 Hz against a 60 Hz world. That is relative jitter.

3. **Water, bubbles and skinned characters are never blended.** Their matrices are in c102, c108 and c54, which are not recorded.
   - Water and bubble also read c96..99, as scalars, so `reads_proj` is true and those scalars are "blended". They are constants, so that does no harm.

4. **No affine groups**, so no camera reference. That means no fill of what only N-1 saw, no scissor warp, and no `camera_back`.

Treating c[0..3] as "the projection" is therefore wrong in two ways. It is not a projection but P times a per-draw affine, and it is not the only one. A term-by-term blend of it would, with the gate removed, be the linear blend analysed in 3.3: good for translation, slightly wrong for rotation.

### 3.2 The extension

**A per-program matrix register.** This already exists: `VshCacheEntry.proj_reg`, keyed by microcode hash, filled when the program is translated. The draft only adds `d3d8_vsh_bound_proj_reg()`. When a draw is recorded, its own register is stored in `InterpDraw.wvp_reg`, and its four values go into the projection's slot of `regs`, so the layout is unchanged.

**Splitting and blending the projective 4x4 (`interp_wvp = on`).** For each matched draw on the 3D target:
1. Take each frame's lens `P` (section 2.4).
   - Preferred source: the frame's consensus lens, the `(A, B, P00, P11, Pxz, Pyz)` most of its primitives agree on (`lens_consensus`). It is used when the draw's own A and B match it, and then the split is exact for any world matrix, including squash-and-stretch.
   - Fallback: the draw's own lens.
2. Compute `X = P⁻¹ M`:
   - `x0 = (Mx - Pxz Mw)/P00`
   - `x1 = (My - Pyz Mw)/P11`
   - `x2 = Mw`
   - `x3 = (0, 0, 0, 1)`
3. Hand `X_A` and `X_B` to the existing `prepare_group` / `blend_group`. Those already do the polar decomposition, the quaternion slerp of the rotation, linear scale and translation, and the cut tests (more than 20° in a frame, or a move of more than half the distance).
   - For X, "the distance" is the world origin's place in view, so the draft adds a floor of 1/50 of the far plane (`g_move_floor`). Otherwise a camera passing near the world origin would count as a cut.
4. Blend the lens parameters linearly. A lens that changed by more than 20% is a cut; less is a zoom.
5. Recompose `M = P X`, write it to the draw's own register, and after the draw write N's value back, so nothing else reads the blended values.

**The camera reference** (fill pass, scissor warp, `camera_back`). The existing candidate search (tier-1 draws whose motions agree within half a degree, weighted by primitive count) now also runs over the wvp-prepared draws. For the level, drawn with an identity world, `X = V`, so its motion is the camera's.
- Orphans of frame N-1 are split, moved with `camera_motion_apply`, and recomposed.
- Unmatched draws of N go through `camera_back` in the same way.
- The scissor warp takes `P00` and `P11` from the consensus lens instead of `pr[0]` and `pr[5]`, which in wvp mode are terms of the combined matrix.

**Skinned characters: held at N (drafted), bones blended (tier 3, designed, not drafted).**

**[corrected 2026-11-25]** The first version of this document said skinned characters "move smoothly through c54". That is wrong. `render-internals.md` shows c54 (Xbox `c[-42..-39]`) holds ViewProj alone: the skinning program applies the bones, which are world-space, and then the camera. So the character's walk through the world is in the bones, and blending c54 blends only the camera.

Blending the camera alone would draw the character where frame N put it in the world, seen from the in-between camera. That is half a frame of the character's own motion away from where it should be, on every other frame. For the Cat, whom the camera follows, it would show as a judder on the one thing the eye is tracking. Rough size: running at 5 m/s, 4 m from the camera, half a frame is 42 mm, about 0.6°, about 5 guest pixels.

The draft therefore holds skinned draws (programs that read constants through `a0`, found with the new `d3d8_vsh_bound_const_indexed()`) at frame N's matrix: `interp_skinned = hold`, the default. The character then stays where frame N put it on screen, which is close to right because the camera trails it (`fLag` 0.09). The cost moves to the floor, which slides under its feet by the same half-step. `interp_skinned = camera` blends the camera instead, for comparing by eye.

Both are stopgaps. The real fix is blending the bones. To blend the pose and the placement:
- Record the palette registers as an extra slot for draws whose program reads by index. That needs one more accessor, for `g_bound_const_indexed`.
- The range is not known. `render-internals.md` gives the layout (`c[v2 * c89.x + c89.z]`, stride 3) but not the value of the base `c89.z`. The palette must avoid the registers the program reads otherwise: Xbox `c[-42..-37]` and `c84..c95`. The guess is host c0..c53 (Xbox `c[-96..-43]`, up to 18 bones), to be confirmed by reading `c89.z` in a constant dump at a skinned draw (`RECOMP_D3D8_VS_DUMP`). Make it a setting, `interp_palette = 0-53`.
- With bones blended, drop the hold: blend c54 as the camera and the bones as the motion.
- Blend each bone linearly, with a cut if any row's length changes by more than 20%. Linear blend skinning is linear in the bone matrices, so a linear bone blend is a linear blend of skinned positions: exact for translation, with the 1/cos(θ/2) shrink of 3.3 for rotation. That is invisible at a limb's per-frame turn of a few degrees.
- The storage is 54×4 floats per skinned draw.

**Matching tiers.** These are unchanged: 1 the same bytes; 2 the same program, shape and textures; 3 the same batch. Tier 2 is what matches a skinned character between frames, and also a vertex-colour-animated mesh.

**Drawn as frame N had it.** These cases are deliberate:

| Case | How it is detected | Why |
|---|---|---|
| Cuts | `prepare_group`'s turn and move limits; a lens change of more than 20%; more than half the 3D primitives cut means the whole frame is held | A jump, not motion |
| Skinned characters (`interp_skinned = hold`) | The program reads constants through `a0` | See above: their world motion is in the bones, which are not blended yet |
| Shadow pass | Target is not the 3D target (`g_scene_target`: the target with most perspective primitives) | The receivers' texture matrices (`shadow.xvu` c4..7) are N's. Blending the casters alone would detach the shadow. The cost: the shadow lags its caster by half a frame, about 8 ms. |
| Composite, HUD 3D items | Orthographic matrix (`lens_of` fails: w row 0, 0, 0, 1) | The composite is identical anyway. HUD pieces animate at 60 Hz, which is acceptable. |
| 2D | `uses_proj` false (screen-space programs) | As before |
| Fixed-function 3D | No `wvp_reg` | Falls back to the old path |

### 3.3 Error analysis

Notation: `M = P X`, a per-frame relative motion `D = X_B X_A⁻¹` turning by θ, and the in-between fraction a.

- **Linear blend of the combined matrix, with P the same in both frames.** Here `M_a = P((1-a)X_A + a X_B)`, which is the same as blending each vertex's view-space position linearly.
  - Exact for translation of the camera or the object, and for changes of scale.
  - For a rotation by θ, points move along the chord, not the arc. At a = ½ they sit at `cos(θ/2)` of their distance from the rotation axis.
  - For a camera yaw that leaves x/z unchanged and multiplies y/z by `1/cos(θ/2)`: a vertical stretch. The error is 0.095% at 5° a frame (300°/s), about 1 px at the edge of a 1920-line frame. It is 1.5% at the 20° cut limit, about 15 px at the edges, seen as "breathing" on fast turns.
  - The angular error at a ≠ ½ is tiny: about 0.04° at θ = 20°, a = ¼.
- **The split blend (the draft).** For rigid motion it is exact at both ends and in between up to the difference between a screw motion and "slerp the rotation, lerp the translation". That difference is O(θ·|t|·a(1-a)), and below a pixel for the motions allowed through.
  - Non-uniform world scale with the consensus lens: exact split, and the stretch is blended linearly through the polar factor.
  - With the per-draw lens fallback, the wrong `P00` scales X's x row. That is exact at both ends; mid-way it mixes a fixed stretch into S, which polar decomposition handles. The error is O(Δs·θ).
- **Lens blend.** A FOV zoom blends the focal length linearly. For the small changes allowed through (20%) the difference from interpolating the angle is negligible.
- **Precision.** The work is done in double from float32 registers. `A ≈ 1.0x`, so `1 - A` loses digits when the far plane is huge; it is used only for the move floor and the log line.
- **What is not fixed.**
  - CPU-positioned particles (tier 3) stay at 60 Hz.
  - The shadow lags half a frame.
  - Draws from push buffers the title fills itself are not recorded (an existing limit). Q6 checks the composite and text draws are recorded.

### 3.4 Interaction with the rest

**Scene in a texture.** This already works: the replay includes the title's `SetRenderTarget` calls, clears and the composite, and `xbox_D3D8InterpBegin` points "the back buffer" at the second image. One side effect: the in-between frame redraws the title's scene texture after N's composite. If the title reads that texture at the start of the next frame (motion blur or feedback), it would see the in-between. Nothing in the traces does that.

**RES_SCALE = 4 cost.** The redraw replays the whole frame at 2560x1920: about 160 draws, a 1024x1024 shadow pass and the composite. That is fill-bound and estimated at 1-2 ms on the GPU. The logs show CPU "rest of frame" at 0.6-3 ms and a gate wait of 13.5-16 ms, so there is room. The gate measures each redraw (`g_redraw_est`) and gives up an in-between frame that would be late, so the worst case is a frame held, not a stall. This has not been measured on the GPU (Q7).

**Post chain.** It runs inside the redraw automatically, adding an estimated 0.5-1 ms to each in-between frame. The AO's fixed noise means there is nothing temporal to reset between real and in-between frames.

**macOS present at 120 Hz on ProMotion.** The logs show `IMMEDIATE`: with VRR on, IMMEDIATE is tried first, then MAILBOX > IMMEDIATE > FIFO_RELAXED > FIFO, overridable with `RECOMP_VK_PRESENT`. Interpolation times its in-between presents itself, at k/n of the period after the gate.
- **Windowed:** WindowServer composites, so there is no tearing, but frames land on the compositor's schedule, which can drop or double them.
- **Fullscreen:** direct-to-display. IMMEDIATE can tear. FIFO gives strict vblank pacing, but at 120 Hz its in-between present must land before the right vblank, which the gate's schedule is built for.
- Recommendation: test fullscreen with `RECOMP_VK_PRESENT=fifo` against the default, with `fps_overlay`. Also check the panel actually runs at 120 Hz, because ProMotion adapts to content (see the WWDC21 VRR session and MoltenVK issue #2259 on fullscreen 120 fps).

---

## 4. Open questions for the builder

**Status after the build (2026-11-25):** Q1 answered: the hub draws into the back buffer (section 2.0, item 1); no HUD is drawn into the scene texture in the front end or clock level. Q3: the scene texture is B8G8R8A8 (DXGI 87), one level. Q4: the auto radius of 750 mm was kept; it looked right in the debug view in all three places. Q7: measured by replay repetition instead of `xctrace` (section 2.0). Q9: the copy with the source bound ran without failures; no validation layer was run. Q10: the Vulkan backend snapshots uniform data per draw, so the ring is unnecessary but harmless. Still open: Q2 (soften), Q5 (W buffer; none seen), Q6, Q8, Q11 (interpolation).

- **Q1. Hub and levels frame structure.** Is there always a scene-sized texture → back buffer transition with all 3D before it and all 2D after? Is any HUD drawn into the scene texture? Check with `RECOMP_HLE_D3D8_TRACE_SWAPS` in the hub and the clock level.
- **Q2. The soften.** Does `post_soften` reach the Cat's soften draw? By reading, no: it requires `screen_copy`. If not, extend `soften_pass` detection to a scene-sized render-target texture drawn to the back buffer a second time, blended. Otherwise CAS is smeared. What the soften is is now known (`filter.xpu`, a 4-tap box); whether the runtime's soften handling reaches it is still open.
- **Q3. The scene texture's format and levels.** Expect B8G8R8A8, one level. `d3d8_post_scene` refuses more than one level and logs it once.
- **Q4. AO radius.** The auto radius is now 5 × near = 750 mm (it was 1.5% of far, which is 7.5 m with this game's fixed 500 m far plane). It is still a starting point. Check the `[POST] camera:` line reads near 150, far 500000 and P11 about 1.921, then tune `post_ao_radius` by eye in the hub and the clock level; 400 to 1200 mm is the plausible range. Consider a debug view that shows AO only; it is not drafted, and is easy to add as a `USE_DEBUG` macro returning `ao`.
- **Q5. Depth mode.** The linearization assumes Z buffering (`D3DZB_TRUE`). If any scene draw uses W buffering (`d3d8_GetWBufferProjection`), depth means something else there.
- **Q6. Are the composite, soften and text draws recorded by the interpolator?** The header lists "draws from push buffers the title fills itself" as unrecordable. If the composite is one, in-between frames would lack it. Probably they are recorded: `render-internals.md` saw the composite in the HLE trace as an ordinary `sprite.xvu` draw, and the text as fixed-function draws through an orthographic matrix (`sub_0012EFC0`). Confirm with `RECOMP_INTERP_DUMP` frames.
- **Q7. GPU time at 4x** with the chain and interpolation, under `xctrace` (Metal System Trace). `[INTERP]` reports only CPU-side redraw time, which includes waiting on the GPU only where the present blocks.
- **Q8. The bone palette range** (tier 3). Read `c89.z` (the palette base) and the largest bone index in a constant dump at a skinned draw. The palette lies outside Xbox `c[-42..-37]` and `c84..c95`; host c0..c53 is the guess. Confirm it before drafting tier 3.
- **Q11. `interp_skinned`: hold or camera?** Hold is the default by reasoning (the camera follows the Cat with lag, so the eye tracks the Cat). Compare both by eye with the Cat running past a fence or a wall edge. Tier 3 removes the question.
- **Q9. Does `rhi_image_copy` work with the source bound as the render target on MoltenVK** mid-render-pass? The feedback path says yes; confirm no validation errors.
- **Q10. Dynamic uniform buffers.** The draft uses a ring of 16 rather than re-mapping one with WRITE_DISCARD. Confirm the Vulkan backend's dynamic buffers rename per map, or keep the ring.

## 5. Risks

- **Slots.** Any slot outside t0-t3, t8-t10, s8-s10, or a declared slot left unbound, means the pass's draws are skipped silently. Every pass declares only what it binds, and it binds every slot it declares. The apply pass uses t0-t2; the title's textures there are restored by `rebind_stage_srvs`, which only happens because the hook is inside `dev_SetRenderTarget`. Moving the hook elsewhere breaks this.
- **The shader never compiled.** The likeliest failures are DXC SPIR-V complaints about `Texture2D<float>` on a depth view (the depth copy already does this, so probably fine) and `Texture3D` (supported per `rhi.h`, untested here).
- **Translucent sprites before the hook** (particles, the sprite batch after the receivers) get AO from the geometry behind them. This is minor at strength 0.5. A fix would need a depth pre-pass split, which is not worth it.
- **A camera-less frame** (only fixed-function 3D, or only orthographic) skips AO that frame, which shows as a flicker if it alternates. It is logged once.
- **Interpolation regressions.** wvp mode changes behaviour for every title with a projection register: a title whose projection register really is a pure projection now has `X` = identity-ish. A pure-P register gives `X = I` and blends to nothing, which is harmless. A title whose c[proj] is an affine view would fail `lens_of` and keep N's, as before. But do run TimeSplitters 2's interpolation once with and without `interp_wvp` before merging, because the reference-camera path changed.
- **Half-frame shadow lag** under interpolation. If visible, blend the shadow receivers' texture matrix (`shadow.xvu` c4..c7, `model.xvu` c4..c7) together with the casters' orthographic matrix, both linearly. Not drafted.
- **Concurrent edits.** `d3d8_device.c` changed while this was written: `note_3d_draw` disappeared, so the hook now anchors after `d3d8_states_apply()`. The diffs were regenerated on 2026-11-25 against the tree with patch 0006 in it, and none of 0006's hunks overlap them: 0006 changes `proj_reg` selection in `d3d8_vsh.c` (around line 1246) and the wide-frames test at `d3d8_device.c` around line 3151. The drafts touch neither. Re-anchor if later edits move them.
- **Per-frame values step at 60 Hz** under interpolation: UV scroll (c9 in level and model) and water time (c10.x). They are not matrices, so neither path blends them. Water waves and scrolling textures move at 60 Hz in front of a 120 Hz camera. Minor; if visible, blend those two registers linearly for matched draws.
- **Characters under interpolation** are held at N for now (section 3.2). Either the floor slides under them by half a step or, with `interp_skinned = camera`, they judder. Only tier 3 removes this, and the Cat is on screen all the time, so tier 3 may be needed before 120 Hz is worth shipping.

## 6. Integration checklist, in order

1. Trace the hub and the clock level with `RECOMP_HLE_D3D8_TRACE_SWAPS` (Q1). Confirm the scene texture → back buffer transition and where the HUD goes.
2. Confirm patch 0006 is in the tree: `grep -n 'g_emit_proj_reg = s->reg_index' src/d3d/d3d8_vsh.c`. Both drafts need its choice of `proj_reg` (section 1). Then apply `post/d3d8_vsh.proj_reg.diff`; it is tiny. Build. Nothing should change.
3. Add `d3d8_post.{c,h}` and `d3d8_post_hlsl.h` (regenerate it with `python3 -I gen_hlsl_header.py d3d8_post.hlsl d3d8_post_hlsl.h`), the CMake line, and `d3d8_device.post.diff`. Build.
   - With every setting off: no `[POST]` lines, and a frame dump identical to before.
4. `RECOMP_POST_SHARPEN=0.5`: the simplest pass, with no camera needed.
   - Check the HUD is unsharpened.
   - Check there are no pipeline or skipped-draw errors.
   - Check the title's textures are intact on the next frame (slots).
5. `RECOMP_POST_SATURATION=1.3`, then an identity `.cube` (`LUT_3D_SIZE 2` with the 8 corners), which should be visually identical, then a real LUT.
6. `RECOMP_POST_BLOOM=1`.
7. `RECOMP_POST_AO=1`.
   - Check the `[POST] camera:` line reads near 150, far 500000, P11 about 1.921, and stays stable.
   - Tune the radius (Q4).
   - Look for halos at the Cat's silhouette against the house, and for stability while the camera is still.
8. `RECOMP_POST_GRADE_SCOPE=all`: movies and menus graded; re-presented frames not darker each time.
9. `RECOMP_RESOLVE_FILTER=sharp`, fullscreen.
10. Settings diff (`recomp_config.post.diff`), then the launcher UI.
11. Apply `interp/interp-after-post.diff` (after the post draft), or `interp/interp-combined.diff` (without it). Run with `RECOMP_FRAME_INTERP=2`.
    - The startup line must say "each program's own oPos matrix".
    - Then follow the interpolation test plan (section 7).
12. Measure the GPU with `xctrace` at 4x, with everything on plus interpolation (Q7).
13. Tier 3 (bones) and the shadow-lag fix, only if the test plan shows they are needed.

## 7. Test plans

### Post-processing

Use frame dumps at the same lockstep tick, with each effect on and off, in:
- the front end (house and Cat);
- the hub;
- the clock level;
- a movie (scope `all` only).

Check these:
- No change with everything off.
- HUD and text pixels identical with any scene effect on. Diff a crop of the menu text.
- AO: no dark rim on the far side of silhouettes, and no shimmer frame to frame with a still camera.
- Bloom: only highlights glow; no fireflies.
- LUT: an identity LUT gives no change.

Run these with `RECOMP_SAVE_DIR`, `RECOMP_MUTE=1` and `RECOMP_WINDOW_BACKGROUND=1` in scripted runs.

### Interpolation

Set `RECOMP_FRAME_INTERP=2` and compare `interp_wvp=on` against `off`.

1. **Report lines.** The `[INTERP]` report counts frames held as 2D, unmatched, cut and late, plus the matched percentage. With wvp on, held as cut should stay low and in-between frames should be shown for nearly every 3D frame.
2. **Accounting.** `RECOMP_INTERP_ACCOUNT=<from>-<to>` over a camera pan in the hub gives the tier and cut breakdown. Expect the level as tier 1, characters as tier 2, and particles as tier 3.
3. **Dumps.** Use `RECOMP_INTERP_DUMP=<prefix>` and `RECOMP_INTERP_DUMP_FROM=<swap>`. Look at an in-between frame beside N-1 and N during:
   - a camera pan: the level should sit halfway;
   - the Cat running, with `interp_skinned` = hold and = camera: hold should keep the Cat where N put it on screen with the floor half a step behind; camera should show the Cat half a step off on every in-between frame (Q11);
   - water in the levels that have it: never blended before;
   - a camera cut: the frame should be held.
4. **Cut stress.** Use the fastest turn the camera allows. Check there is no breathing at the edges and no missing geometry at the screen edges. Compare with `RECOMP_INTERP_FILL=0` to see the fill working.
5. **Regression.** Run TimeSplitters 2's existing interpolation scene with wvp on and off.
6. **Present.** Run fullscreen at 120 Hz with `fps_overlay`, the default present mode against `RECOMP_VK_PRESENT=fifo`. Watch for tearing and uneven pacing.

---

## 8. Files

All drafts carry the UNBUILT AND UNTESTED header.

`patches/drafts/post/`:
- `d3d8_post.h`, `d3d8_post.c`: the module (rhi.h only), with settings, the `.cube` loader and camera recovery.
- `d3d8_post.hlsl`: all passes; one source, one `PASS_*` macro per compile.
- `d3d8_post_hlsl.h`: the HLSL as a C string, generated by `gen_hlsl_header.py`.
- `d3d8_device.post.diff`: the hook, the probe, the grade at present, shutdown.
- `d3d8_vsh.proj_reg.diff`: `d3d8_vsh_bound_proj_reg`.
- `recomp_config.post.diff`: settings for the file and the launcher.
- `CMakeLists.post.diff`
- `d3d8_display.resolve_filter.diff`: optional Catmull-Rom resolve.
- `post-combined.diff`: all of the above as one patch, new files included.

`patches/drafts/interp/`:
- `d3d8_vsh.interp.diff`: the same `d3d8_vsh_bound_proj_reg` accessor, plus `d3d8_vsh_bound_const_indexed`.
- `hle_d3d8_interp.wvp.diff`: per-program world-view-projection: split, blend, camera reference, register hygiene, shadow and orthographic exclusions, skinned draws held (`interp_skinned`).
- `interp-combined.diff`: both, for a tree without the post draft.
- `interp-after-post.diff`: the same for a tree that has `post-combined.diff` applied (leaves out the shared accessor).

Every diff is against the tree as of 2026-11-25, patch 0006 included, and was dry-run against copies of the current files.

## 9. Sources

- `docs/agents/render-internals.md` (the rendering-internals agent, 2026-11-25): shader constant tables, the camera (`sub_000CE310`, near 150, far 500000, FOV 55°), frame timing (`dt` = 1/60), `filter.xpu` and the composite through `sprite.xvu`.
- `patches/0006-widescreen-projection-register-and-wide-frames.patch` (the widescreen agent): `proj_reg` from the instruction that writes `oPos`.

- Jimenez, Wu, Pesce, Jarabo, "Practical Realtime Strategies for Accurate Indirect Occlusion", SIGGRAPH 2016 course (GTAO: horizon search, cosine-weighted arc integral, multi-bounce fit). Intel's XeGTAO (github.com/GameTechDev/XeGTAO, MIT) was consulted from memory for the distance-falloff form; no code was copied.
- AMD FidelityFX Contrast Adaptive Sharpening, gpuopen.com/fidelityfx-cas/ (MIT): the sharpen-only CAS filter.
- Jimenez, "Next Generation Post Processing in Call of Duty: Advanced Warfare", SIGGRAPH 2014 (13-tap downsample, tent upsample, Karis average).
- Adobe, "Cube LUT Specification 1.0": https://kono.phpage.fr/images/a/a1/Adobe-cube-lut-specification-1.0.pdf
- MoltenVK issue #2759: an HDR colour space sets `wantsExtendedDynamicRangeContent` on macOS. https://github.com/KhronosGroup/MoltenVK/issues/2759
- MoltenVK issue #2259: fullscreen 120 fps on macOS. https://github.com/KhronosGroup/MoltenVK/issues/2259
- Apple, `CAMetalLayer.displaySyncEnabled`: https://developer.apple.com/documentation/quartzcore/cametallayer/displaysyncenabled
- Apple, WWDC21 "Optimize for variable refresh rate displays": https://developer.apple.com/videos/play/wwdc2021/10147/
- MJP (Matt Pettineo), "SampleTextureCatmullRom" (the 9-tap bilinear Catmull-Rom), gist, 2016.
- The code itself:
  - `recompose/src/d3d/{rhi.h, rhi_vulkan.c, d3d8_display.c, d3d8_depthcopy.c, d3d8_device.c, d3d8_vsh.c}`
  - `recompose/src/hle/{hle_d3d8_interp.c, hle_d3d8_record.c, hle_d3d8.c}`
  - `recompose/src/config/recomp_config.c`
  - `recompose/titles/catinthehat/{CMakeLists.txt, src/recomp_manual.c}`
  - the game's `.xvu` programs, disassembled with `tools/analysis/xvu_disasm.py`
