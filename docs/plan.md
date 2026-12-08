# The Cat in the Hat (Xbox, 2003): plan for a native Mac port

## What's on the disc (checked 2026-11-24)

| Item | Finding | Why it matters |
|---|---|---|
| Image | 1.66 GB xiso, 195 files, valid XDVDFS | Recompilers read it directly |
| Program | `default.xbe`, 2.8 MB, title ID 56550028, built as `c:\Projects\CatInTheHat\code\Xbox\Release\Xbox.exe` | 1.4 MB of x86 game code |
| Xbox SDK | **XDK 5659** for every library (D3D8, DSOUND, XAPI, XMV, XACT) | Recompose already runs two 5659 games as playable ports (Gladius, Rainbow Six 3), so its support for this SDK version is proven |
| Leftover source | Three demand-loaded sections hold leftover original C source: the hub, the front end and a test level | Real function, variable and file names. The hub and menus are effectively already decompiled |
| Debug strings | ~1,900 strings containing original function names | Lets us name most game functions quickly |
| Levels | `data/*/*.wad` archives with `.inf` tables of contents (16-byte name, offset, size) | Simple format, already readable |
| Asset types | Meshes (MSH/MSB, 1,019 each), scripts (SCR, 348), level data (LDF, 283), 24-bit images (R24), PCM audio, DDS textures | Needed for texture packs and model upgrades |
| Audio | XACT wave banks (`.xwb`, 891 MB) | Supported by the Xbox audio layer |
| Video | 8 XMV movies (Xbox WMV) | FFmpeg can decode XMV on the Mac |
| Shaders | 14 tiny NV2A vertex/pixel programs | Easy to translate and to replace with better ones |

The Windows PC version is a different, weaker game by Digital Eclipse (fewer bosses, no bonus levels), so the Xbox version is the right base.

## Strategy

**Static recompilation with Recompose, then gradual replacement with readable C.**

1. **Recompile.** Recompose turns the Xbox program into C and runs it on a native runtime: Xbox kernel, Direct3D 8, audio and input on Mac.
   - On Apple Silicon it renders through Vulkan on MoltenVK.
   - TimeSplitters 2 and BLiNX already run there at 60 fps with sound.
2. **Name everything.** The XbSymbolDatabase names the SDK functions. The leftover source and the debug strings name the game's own functions.
3. **Replace gradually.** Recompose lets any recompiled function be swapped for hand-written C. We start with the hub and menus, which already have source, then cover the systems we want to upgrade (camera, HUD, renderer setup).
4. **Enhance in the runtime layer.** Resolution, widescreen, frame rate and texture packs live in the renderer, so the game logic stays untouched and stable.

### Why not the alternatives

| Option | Verdict |
|---|---|
| XboxXBERecomp (TGP482) | Strong tool, but its renderer is Direct3D 12 and Windows-only |
| sp00nznet xboxrecomp | Builds on macOS, but its Mac renderer is OpenGL 3.3 and it has no video decoder there |
| Full rewrite of the engine (Rust would fit here) | Months of work just to match the original. Worth considering later, once the recompiled port documents how everything works |
| Only playing it in xemu | Runs on Mac, but upgrades are limited. Useful as a behaviour reference, though it needs BIOS files dumped from your own Xbox |

**Language:** C for the port (that's what the recompiler outputs and links against) and Python for tools. Rust isn't needed here, though an optional asset viewer or texture-pack tool could use it.

## Upgrades, roughly ordered by value for effort

1. Native Apple Silicon app with controller support (Xbox, PlayStation, Switch pads) and keyboard rebinding
2. Higher internal resolution (Retina or 4K), anti-aliasing and anisotropic filtering
3. Widescreen and ultrawide: widen the camera's field of view and re-anchor the HUD (the leftover source includes the HUD layout code)
4. 60 fps or higher via Recompose's frame interpolation, checked level by level for physics or timing bugs
5. Faster loading and skippable logos
6. FMVs decoded with FFmpeg, with optional upscaled replacements
7. Texture dump and replacement packs (hash each texture as it loads) and upscaled textures
8. Better lighting: replace the 14 original shaders with modern ones (soft shadows, bloom, color grading)
9. Saves in `~/Library/Application Support`, plus a level select and the game's debug and test level (`Lvl_Test` is still in the code)
10. Restore cut content documented by The Cutting Room Floor, if any of it is still on the disc
11. Later: higher-detail models for Cat and the props, and mod support

## Work plan

| Phase | Work | Done when |
|---|---|---|
| 0. Setup | Project folder under git. Install Xcode command-line tools, CMake, Ninja, the Vulkan SDK (MoltenVK), Python with `capstone`, Java with Ghidra, and the `ghidra-xbe` extension | Recompose's own macOS tests pass |
| 1. Recon (mostly done) | Map the XBE, name the SDK functions, name game functions from the leftover source and strings, document the WAD/INF format | Function map file. Every WAD lists and extracts |
| 2. Bring-up | Run the Recompose pipeline. Fix blockers one by one in a bring-up log: logos → title screen → hub → first level | First level playable |
| 3. Full game | Every level, bonus level and boss; saves; FMV; music and sound. A headless test driver plays scripted inputs and compares screenshots | All 36 level files load. A full playthrough works |
| 4. Enhancements | The upgrade list above, each behind a setting and checked against the original look | Each upgrade can be toggled and has before/after screenshots |
| 5. Readable code | Replace recompiled functions with hand-written C, starting with the hub and menus | Those systems run from readable source with no behaviour change |
| 6. Packaging (designed 2026-11-26: `docs/product.md`) | A `.app` bundle. On first run it builds the game from the player's own disc. No game code or files ship. (A this-Mac-only app, `tools/make-app.sh`, exists since 2026-11-26 for playing; it holds game code and is never shared) | It installs on a clean Mac from just your disc image |

### How I'd work

- **Small, verified steps.** Every fix gets a reproduction, a single change and a re-test, like the Seagallop menu fix.
- **Automated testing.** A driver script injects controller input, takes screenshots and logs state, so I can check progress without you playing every build.
- **Reverse-engineering tools:** REA (already installed) plus Ghidra with the XBE loader to decompile and trace functions. xemu can serve as ground truth if you have BIOS files from your own Xbox.
- **Parallel work.** Independent questions (asset formats, an SDK function, a level bug) can go to sub-agents.
- **Bring-up log.** One document records every blocker and its fix, so the work can be picked up later or shared upstream.

## Skills and tools to add

| Item | Source | Purpose |
|---|---|---|
| Ghidra + Java 21 | Homebrew (`ghidra` cask) | Decompiler engine. The REA skill also needs it as a backend |
| ghidra-xbe | github.com/XboxDev/ghidra-xbe | Opens XBE files in Ghidra and names XDK functions via XbSymbolDatabase |
| ghidra skill (mitsuhiko/agent-stuff) | GitHub, Apache-2.0 | Headless Ghidra workflow (decompile, call graphs, strings) for Claude |
| Reverse Engineering plugin | Anthropic plugin directory (community) | General reverse-engineering workflow skill |
| Recompose | github.com/Joshspeakman/recompose, GPL-3.0 | The recompiler and Mac runtime |
| extract-xiso or xdvdfs | Homebrew / GitHub | Disc extraction. A read-only Python extractor already exists in this project |

I'll read each one before installing it, and nothing gets installed without your OK.

## Ground rules

- Only use a disc you own. Recompose requires that, and the port must never ship game code or files. Each player builds from their own copy.
- The leftover Magenta source is for local reference only. It never gets published.
