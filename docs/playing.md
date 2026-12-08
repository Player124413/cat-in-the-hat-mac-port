# Playing the port

## Start it

```bash
~/cat-in-the-hat-port/tools/play.sh
```

- It opens a window with sound. Close the window to quit.
- On first run it makes `play/` in the project, with its own copy of the game folder (an APFS clone, so it takes no extra disk space).
- The log of the last session is `play/last-run.log`.

### Or as a Mac app

`app/The Cat in the Hat.app` (added 2026-11-26) starts the game the same way `play.sh` does, with a double-click. Drag it to the Dock or into Applications if you like. It uses the same `play/` folder, so saves, settings, the HD textures and movies, the log and the sound recording are all shared with `play.sh`.

- Make it again after each rebuild of the game: `~/cat-in-the-hat-port/tools/make-app.sh`. That only copies and signs; it never starts the game.
- A double-click can't pass switches like `PLAY_HD=0`. Put them in `play/app-env` instead, one per line (for example `PLAY_HD=0`).
- If it can't start, it shows an alert saying why. Otherwise problems go to `play/last-run.log` as with `play.sh`.
- It holds the game's code, so it's for this Mac only: `app/` is kept out of git and must never be uploaded or given to anyone.
- Checked 2026-11-26 with a muted background run of the app's own game on throwaway saves, with a bare environment as Finder gives it (no `env.sh`): it drew with the Vulkan pieces inside the app, played the HD intro movie, loaded the HD textures, ran at 120 with in-betweens, played sound, and reached the in-game pause menu. Not yet opened by an actual double-click.

## Controls

**Controller.** A PS5 DualSense, PS4, Xbox or Switch Pro pad works through SDL3, over USB or Bluetooth. Connect it before you start the game. The first pad found is player 1. A PS5 pad hasn't been tested on this port yet, but SDL3 supports it.

**Keyboard** (player 1, together with the pad):

| Key | Xbox button |
|---|---|
| Arrow keys | Left stick (walk) |
| I / J / K / L | Right stick (camera) |
| Z | A (jump, confirm) |
| X | B (back) |
| A | X (umbrella attack) |
| S | Y |
| Enter | START |
| Backspace | BACK |
| Q / W | White / Black |
| E / R | Left / right trigger |

These are set in `config/input_bindings.json`. Change that file to rebind.

On a PlayStation pad, Cross = A, Circle = B, Square = X and Triangle = Y.

## Getting into the first level

1. The four boot logos are skipped (see `skip_movies` below). Press START through the copyright card, the opening movie and the title screen. At the front door, pick Start Game, then New Game. An opening cutscene plays.
2. In the hall, the Fish talks for a while. Press A to move through it.
3. You start at the bottom of the stairs. Tap right once to walk to the grandfather clock. That's the first level.
4. Press A at the clock, then A again to answer yes to "Do you want to enter this level?".

In the hall, one tap walks the Cat to the next stop. Hold the stick to keep going.

## Saves

- Saves go to `play/game/UDATA/56550028/`. They stay there between sessions, because `play.sh` never re-copies `play/game` once it exists.
- The game writes its own title files there at boot. A real save slot hasn't been tested yet: the scripted runs never get far enough to save.
- To start completely fresh, delete the `play/` folder.

## Settings

The game reads `play/user/titles/56550028.conf` at start. It's created on first run, and each line is explained there. What has been tested on this game:

| Setting | State |
|---|---|
| `resolution_scale = 1` (default) | Works |
| `resolution_scale = 4` | On in `play/` since 2026-11-24 (2560x1920 inside, shown at the window's size). 2 and 4 both render the front end and the clock level correctly in scripted runs (patch 0005); not yet checked by hand. Set it to 1 or 2 if the game runs slowly. |
| `anisotropy = 16` | Works, and is already on in `play/`. Textures stay sharp at an angle. |
| `widescreen = 1` | On in `play/` since 2026-11-25: a true 16:9 picture with more view at the sides; menus, HUD and text sit in a centred 4:3 box; movies show between bars. Checked in screenshots of the front end, hub and clock level only. The doubled menu letters while they fly in are fixed (patch 0015), and so is the score counter showing twice in levels (patch 0023). Set it to 0 for the 4:3 picture. |
| `post_ao`, `post_bloom`, `post_sharpen`, `resolve_filter` | On in `play/` since 2026-11-25: soft contact shadows, a light glow on the brightest parts, sharpening of the 3D picture and a sharper scale to the window. Menus, HUD and text are left alone. Subtle at these values; checked in scripted runs only. Set the first three to 0 and `resolve_filter = box` for the picture as before (the old file is kept as `56550028.conf.before-post`). Each line is explained in a freshly written conf, and in `docs/agents/post-and-interp.md`. |
| `skip_movies = vug, universal, dreamworks, magenta` | On in `play/` since 2026-11-25: the four boot-logo movies (about a minute) are skipped, and the copyright card shows about 3 s after start. The opening movie still plays, and START skips it as before. Delete the line to see the logos again. Checked in a scripted run. |
| `button_style = auto` | On in `play/` since 2026-11-25. With a PlayStation pad (PS3, PS4, PS5) connected at start, the game's button pictures show Cross, Circle, Square and Triangle instead of A, B, X and Y (from `hd-pack/packs/@playstation-buttons/`, made from the game's own art). `auto` is the default, so this already happens with a PlayStation pad; `playstation` or `xbox` forces one. Needs the HD textures on (`PLAY_HD=0` shows the Xbox pictures). |
| `pause_in_background = 1` | On in `play/` since 2026-11-25. When you click away from the game window, the game and its sound pause; they carry on when you click back. Not yet tried by hand. The settings file before these three were added is kept as `56550028.conf.before-qol`. |
| Xbox wording | Gone from the save-space warning and the Dashboard message (added 2026-11-25, always on). `CITH_XBOX_TEXT=1 ~/cat-in-the-hat-port/tools/play.sh` keeps the original text. |
| `shadow_soft = 1.5` | On in `play/` since 2026-11-25. Softer shadow edges under characters. Checked in scripted runs of the clock level at 2x. Since 2026-11-26 it costs about a quarter of what it did (patch 0030); before that it was what made the hall too heavy for 120 frames a second at 4x. Since 2026-11-26 the floor shadows no longer have a light outline round them on dark floors (patch 0033). |
| `frame_interp = 1` | **Off in `play/` since 2026-11-26** (the file before is `play/user/titles/56550028.conf.before-interp-off`; set `frame_interp = 2` to turn it back on). With it on, identical objects (the tan crate stacks in Boiler Bonanza) flickered while the camera moved: for one in-between frame each crate was drawn halfway to its neighbour. Patch 0038 fixes that, checked on one scripted route; it stays off until it has had more play. What it does when on: 120 frames a second on a 120 Hz display while the game still runs at 60: each frame is drawn a second time with the camera, the level and the characters halfway to where they were. Creatures animated in their own vertex data (the hall plant, the tree creature) are blended too since patch 0022 (`interp_vertices = 0` keeps them at 60). Where the in-between frames would not fit in the graphics chip's time, the port measures that and skips them, so the game keeps its 60. In scripted runs at the play/ settings (4x) the hall, Trouble Bath and Wishy Washy all show 120 since 2026-11-26 (patch 0030; before it the hall showed 60). Not yet checked by hand. Needs a 120 Hz display to see. Since 2026-11-26 (patch 0035) the switch between 120 and 60 in busy places such as the kitchen happens at most every couple of seconds rather than every few frames, which showed as a flicker. If the game stutters or slows, set it to 1. The settings file before this and `post_rim` were added is kept as `56550028.conf.before-interp-rim`. |
| `post_rim = 0.6` | Was on in `play/` from 2026-11-25; **off (`post_rim = 0`) since 2026-11-26** at the player's request, for the outlines below (the file before is kept as `56550028.conf.before-rim-off`). A soft light along the outlines of characters and objects, standing in for the per-pixel lighting the game can't have. Needs `post_ao` on. Subtle; 0 or no line turns it off. Checked in scripted runs of the hub. It draws the light outlines along the edges of platforms and objects seen in the levels (2026-11-26). |
| `vsync` (default 1 on macOS) | Since 2026-11-25 (patch 0020): frames wait for the display, so the picture no longer tears in fullscreen. `vsync = 0` in the settings file goes back to the old way (can tear, never waits). |
| `water = 1` | On in `play/` since 2026-11-26 (the settings file before it is kept as `56550028.conf.before-water`). The water in Trouble Bath bends what's under it as it ripples, with a soft sheen toward the distance and sun glints on the ripples. Checked in scripted runs of Trouble Bath at the play/ settings; not yet by hand. Wishy Washy has no water of this kind (its suds are ordinary scenery), so nothing changes there. 0 or no line keeps the water as the game draws it. |
| `fps_overlay = 1`, or F9 while playing | Shows the frame rate |
| `fullscreen = 1`, or Alt+Enter while playing | Fullscreen |

## HD textures

`play.sh` loads every texture pack under `hd-pack/packs/`. A second pack, `hub-4x` (added 2026-11-25), covers the rest of the hub: 98 textures, among them the four dialogue portraits and Sally's face, hair and dress, upscaled plainly with no face-inventing model. The first one, `clock-route-4x`, replaces 120 of the textures seen in the front end, the hub and the clock level with AI-upscaled 4x versions (particles and flat-colour textures are left as they are). A third pack, `rest-of-game-4x` (added 2026-11-25), covers the rest of the game: 1,389 textures from every level, upscaled the same plain way. Only the textures a level uses are loaded, about 550 MB for the hub and the clock level; other levels haven't been measured by hand yet. It was checked in a scripted run only (134 replaced, none rejected, same frame rate), and costs about 550 MB of memory. `PLAY_HD=0 ~/cat-in-the-hat-port/tools/play.sh` plays with the original textures.

## HD movies

`play.sh` plays the upscaled movies in `hd-movies/FMV/` (2560x1920, made from the game's own eight movies) in place of the originals. In widescreen a movie sits between side bars. START skips a movie as before. A movie with no file in that folder, or a file that can't be read, plays as the game has it. Checked in scripted runs: the four boot logos, the intro and the trailer; not checked: the two ending movies and the intro played to its end. `PLAY_HD_MOVIES=0 ~/cat-in-the-hat-port/tools/play.sh` plays the original movies.

## Sound

`play.sh` runs the game's sound on the emulated Xbox sound chip (`RECOMP_AUDIO=apu`). The game's own sound code drives it, so 3D sounds (the photo checkpoint, creatures, level machinery) are placed and balanced against the music the way the console does it.

- The other path, `RECOMP_AUDIO=native ~/cat-in-the-hat-port/tools/play.sh`, replaces the game's sound code. It plays this game's 3D sounds about 8 dB too loud, which buries the music, so it isn't the default. `docs/bringup.md` has the measurements.
- Each session's sound is recorded to `play/last-run-audio.wav`, about 23 MB a minute, replaced at every start. If something sounds wrong, the recording and `play/last-run.log` are enough to find it without test runs. `PLAY_RECORD=0 ~/cat-in-the-hat-port/tools/play.sh` turns recording off.
- Not confirmed by ear yet on this path: one scripted run through the clock level, checked by measurement only.

## If something goes wrong

- **Coloured squares over the collectible swirls.** Seen 2026-11-26 in a session from the saved game; not reproduced in scripted runs. The log of that session showed the game binding one or two objects a frame that the port refused as "not a texture" and drew as a white square. Patch 0039 reads them as the console would. If squares still show, press F11 while they are on screen and keep `play/last-run.log`: a line starting `[HLE-D3D8] shadow texture bind of` names the object.
- **Bubbles over the vents in Boiler Bonanza.** These are the game's own: the level has bubble-generator objects (`BUBGEN`) and draws them with the game's "huge bubble" pictures (`AHUGEBUB`, `CHUGEBUB` in `Global.wad`), tinted orange for the hot ones. Not compared against a real console.


Keep `play/last-run.log` and say what you were doing. The log records every sound, file and input event, so it's usually enough to find the cause.
