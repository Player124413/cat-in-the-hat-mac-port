# Widescreen (true 16:9, Hor+): The Cat in the Hat

Status: working with `RECOMP_WIDESCREEN=1`. The 3D view is widened (more at the sides, same vertical view). The 2D layer sits in a centred 4:3 box, and movies and 2D-only screens are shown 4:3 between bars. With widescreen off, nothing changes: every hook returns early when the runtime's Hor+ factor is 1. Known issue: a doubled copy of the front-end menu letters while they fly in (see the end).

Addresses are XBE virtual addresses; `sub_X` is the function at X.

## How the game builds its camera

| Function | What it is | Notes |
|---|---|---|
| `sub_000CE520` | Per-frame camera setup | Calls `sub_000CE120`, `sub_00076430` and `sub_000CE310`. CE120 and CE310 are also called from `sub_0009F150`, `sub_0009FC10`, `sub_000A02B0`, `sub_000A05E0` and `sub_000A0E20` |
| `sub_000CE120` | Culling frusta | Gets the screen size from `sub_00134650`. Half-width → `[0x28C3E0]`, half-height → `[0x28A3C4]` (scaled by `[0x2115F4]`, plus the pad `[0x2114DC]`). Focal length `[0x28A3C0]` = halfH / tan(fovy/2). Builds 3 off-centre perspective matrices with `sub_000A66C0(l,r,b,t,zn,zf,focal,out)` into `0x2C0F40`, `0x2C10C0` and `0x2C0E00`. Restores the unpadded half-width at the end |
| `sub_000CE310` | View, cull planes, projection | Multiplies by the view `0x2C0CA0` (`sub_0017FB96` = D3DXMatrixMultiply). Extracts the 6 cull planes with `sub_0004E700` from view × CE120's matrices into `0x2C9440` and `0x2C1000` (these are what `sub_0009B350` tests spheres against). Screen mapping `sub_000A5D70(halfW, halfH, …)`. Then `push 0x3FAAAAAB` (aspect 4/3, at `0x000CE483`) into `sub_0017F823` → `0x2C1080`. Then SetTransform(PROJECTION, `0x2C1080`), SetTransform(VIEW, `0x2C0F80`), and ViewProj → `0x2C1100` |
| `sub_0017F823` | D3DXMatrixPerspectiveFovLH(out, fovy, aspect, zn, zf), stdcall `ret 0x14` | Its only caller is CE310 |
| `sub_00134650` | Screen-size query (uint32 *w, uint32 *h), cdecl | About 32 callers |
| `sub_0016AC90` | SetTransform | PROJECTION is also set at `0x000E123E`, `0x000EA06A` and `0x0010A5E0` (all re-set `0x2C1080`), and at `0x0012F029` (see 2D below) |
| `sub_000FC080` | 640x480 orthographic camera (OrthoLH `sub_0017F8B7`, z 100..10000, plus LookAt `sub_0017FC79`) into `0x2C1100` | HUD and menu 3D items (cupcake, hands, fishbowl) |
| `sub_0012EFC0` | 2D set-up: OrthoOffCenterLH (`sub_0017F92B`) over 0..w × 0..-h from `sub_00134650`, z 1..1000, then SetTransform(PROJECTION) | Text and 2D sprites: fixed-function, untransformed vertices. Called by `sub_0012EDA0` and `sub_00140380` |
| `sub_000E6EE0` | Shadow light's orthographic camera | Left alone |

Per-object world × ViewProj is formed in the draw functions (`sub_0011A440` models, `sub_000E6590` skins, `sub_0010BF10` water: see render-internals.md, Q2). Shader projection registers (hardware index = 96 + D3D index): c[0] = 96 for most programs, c[6] = 102 for water, c[12] = 108 for bubbles, c[-42] = 54 for skinned characters. Each of the last three also reads c[0] for something else.

## What was wrong before

The runtime's generic Hor+ scaled one shader register (the default 60, then 96), so:
- The hub and the levels drew the 3D squeezed into a centred 4:3 box, with stretched sky or clear colour at the sides (`gfx2/shots/f015.png`, `f021.png`).
- Culling was still 4:3.
- Fixed-function text was stretched a third too wide (`gfx2/shots/f021.png`: "Grandfather Clock").
- Movies were stretched to 16:9 (`gfx2/shots/f002.png`).
- Front-end letters were doubled.

## Changes

### Title project (`recompose/titles/catinthehat`, not covered by a patch)

1. **`src/recomp_manual.c`**, section "The Cat in the Hat: widescreen (Hor+)". All of it is keyed on `xbox_D3D8ClaimHorPlus()`, which returns 0.75 with widescreen on and 1 with it off. Claiming also stops the runtime scaling a register itself.
   - `sub_0017F823` wrapper: aspect argument (`[esp+12]`) / factor. This widens the camera. Every shader's world-view-projection derives from `0x2C1080`, so all programs get it with no register scaling.
   - `sub_000CE120` wrapper plus `sub_00134650` wrapper: while CE120 runs, the screen-size call returns width / factor. This widens all three culling frusta, so the cull planes match the wider view (no pop-in at the sides). CE310's screen mapping uses the same widened half-width, so the game's own world→screen projections stay consistent.
   - `cith_widescreen_init()` (called from `main()`, step 5c) does two things. It calls `xbox_D3D8SetWideFramesAuto(1)`, so frames with no perspective 3D (movies, credits, 2D screens) are shown 4:3 between bars. It also registers `xbox_D3D8SetScreenSpaceTest(cith_screen_space_test)`: any fixed-function draw whose projection is orthographic (w column (0,0,0,1)) is reported as screen-space, with its x extent in game pixels from world×view×proj. That puts the text, sprites and the 2D-in-3D HUD in the centred 4:3 box, with full-width ones (fades, backdrops) still spanning.
2. **`src/main.c`**: step 5c calls `cith_widescreen_init()` before the stack is set up.
3. **`CMakeLists.txt`**: `recomp_title_widescreen(HOR_PLUS REGISTER 96 102 108 54)`. This declares the projection registers, so each program is classified 3D/2D by the right one. New wrappers need `scripts/recompile.py … --from disasm` before the build.

### Runtime: `patches/0006-widescreen-projection-register-and-wide-frames.patch`

- `src/d3d/d3d8_vsh.c` (`compile_shader`): of the title's declared projection registers, use the one the program's `oPos` write reads directly. Only sources the MAC opcode actually reads count. Before, "main register wins if read at all" gave water, bubbles and skinned characters c[0]. The skinned HUD hands and characters were then judged 3D or 2D by the wrong matrix: the HUD was stretched, and the fishbowl cut-scene frame was judged 2D.
- `src/d3d/d3d8_device.c` (`d3d8_place_2d_draw`): `xbox_D3D8SetWideFramesAuto` counts a perspective draw onto a scene-sized render target (`d3d8_target_is_screen`), not just onto the back buffer. The game draws its levels into a 640x480 texture and composites it, so before this the clock level and front end were judged "no 3D" and shown 4:3 between bars, with the widened camera squeezed.

## Verification

Scripted runs with `tools/run.sh`, using the input sequence from `recompose/games/_pipeline/catinthehat/gfx-batch.sh` (front end, intro movie, hub, level select, fishbowl cut-scene, Grandfather Clock level), 175 s, one shot every 5 s. Shots are under `recompose/games/_pipeline/catinthehat/<tag>/shots/`. Logs are in `recompose/games/_pipeline/catinthehat/runs/<tag>.err`.

| Run | Settings | Result |
|---|---|---|
| `gfx2` | old widescreen (before this work), RES 2 | The "before" shots: `f015` and `f021` (3D squeezed into a 4:3 box with sky at the sides, stretched text), `f002` (movie stretched) |
| `gfx3` | widescreen off, before this work | 4:3 reference |
| `ws4` | `RECOMP_WIDESCREEN=1`, RES 1 | Front end `f008`; hub `f015` (mirror round, dialogue text in the centred box); level select `f021` (HUD and "Grandfather Clock" correct aspect, in the box); loading `f024`; fishbowl cut-scene and clock level `f030`-`f034` (gears round); movie `f002` and credits `f004` 4:3 between bars |
| `ws8` | `RECOMP_WIDESCREEN=1`, `RECOMP_RES_SCALE=4` | Same as `ws4` at 4x: `f002`, `f008`, `f010`, `f015`, `f021`, `f030`, and the clock level `f033` (clock face and gear round, character shadows in place). No side bands, no missing geometry at the edges |
| `ws11` | `RECOMP_WIDESCREEN=1`, RES 1, final build | Repeats `ws4` with the build as left (debug code removed): hub `f015`, level select `f021`, clock level gameplay `f034` (wide view, gears round, platforms and enemies drawn to both edges, shadows in place) |
| `ws9` | widescreen off, RES 2, aniso 16 (the `gfx3` settings) | Same framing as `gfx3` (`f008`, `f015`, `f021`): 4:3, one copy of the menu letters, no `[CITH] widescreen` lines in the log |
| `ws10` | widescreen off, RES 1 | 4:3 as before (`f015`, `f033`); no `[CITH] widescreen` lines |

With widescreen on, the log shows `[CITH] widescreen: camera and culling widened by 1.3333` and `[CITH] widescreen: orthographic fixed-function draws placed as 2D` once each. With it off, neither appears and every hook returns early (factor 1).

Culling cross-check against the orchestrator's camera notes: `sub_000CE310` extracts the cull planes into `0x2C9440`/`0x2C1000` from `0x2C0CE0` and `0x2C0E00`, which are `sub_000CE120`'s matrices, widened by the CE120 wrapper. Nothing pops in at the screen sides in the hub or the clock level.

Patch check: `patches/0001`-`0006` apply in order to a clean `git archive HEAD src` export, and 0006 applied to the pristine copies reproduces the tree's `d3d8_device.c` and `d3d8_vsh.c` byte for byte.

## What's left / caveats

- **Front-end menu letter fly-in shows a doubled copy** (about 3 s, while the menu letters fly in: `ws8/shots/f008.png`, `ws4/shots/f008.png`). The second copy sits at 4/3 of the right offset with wider glyphs, so it is a stretched 4:3 copy. It appears only when the frame is presented 16:9: widescreen off shows one copy (`ws9/shots/f008.png`). Evidence so far: the letters' own world-view-projection (skinned program, c[54], w about 250) is widened as it should be; a debug run (`ws7`) found no 2D draw class in the front end that escapes the box or misses the squeeze. Root cause not found; it may be a previous-frame or feedback copy of the scene target. The doubling was there before this work as well (`gfx2`). Settled frames of the menu are correct.
- **The HUD sits in a centred 4:3 box**, not anchored to the screen edges. This keeps 2D elements the game positions by projecting 3D points lined up with the 3D (Hor+ moves a point at 4:3 offset d to 0.75d, the same as the squeeze). The hub fishbowl HUD is cut at the box's left edge, as it is at the screen edge on the original.
- **The big translucent "D" in hub dialogue** is the game's own dialogue art (it is there with widescreen off too, `ws10/shots/f015.png`); with widescreen on it sits at the right edge of the 4:3 box. Not otherwise analysed.
- **Horizontal resolution**: the scene target is still 640 wide (times `RECOMP_RES_SCALE`) and is stretched to 16:9, so horizontal detail is 3/4 of vertical. Use `RECOMP_RES_SCALE` 2 or more.
- **Frame interpolation** reads the projection from the first declared register, now c[96] (it was the runtime default before). Whoever works on interpolation should check it against `REGISTER 96 102 108 54`.
- **Shared runtime code**: 0006 changes `d3d8_vsh.c` and `d3d8_device.c`. It needs the Windows TS2/BLiNX regression before going upstream. Change (b) only affects titles that call `xbox_D3D8SetWideFramesAuto`.
- **Rebuild note**: the title wrappers (`sub_0017F823`, `sub_000CE120`, `sub_00134650`) need `scripts/recompile.py games/CatInTheHat/default.xbe --work-dir games/_pipeline/catinthehat/out --project titles/catinthehat --game-name "The Cat in the Hat" --from disasm` before the build in a fresh tree.
- Not checked: every level and mini-game (only the hub and Grandfather Clock), split or alternate camera paths (`sub_0009F150` and the other CE120/CE310 callers share the same wrappers, so they should be covered).
