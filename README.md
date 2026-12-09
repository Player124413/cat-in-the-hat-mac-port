# The Cat in the Hat Mac Port

**Play the 2003 Xbox game *The Cat in the Hat* natively on an Apple Silicon Mac.** True widescreen, up to 4x the original resolution, optional HD textures and any modern controller. It isn't an emulator: the game is rebuilt as a native Mac app from your own disc.

[![The Cat in the Hat running natively on a Mac, in widescreen with HD textures](docs/images/hero.jpg)](https://pushbackgames.com/cat-in-the-hat/)

> Unofficial fan project, **early test build**. It contains no part of the game. **You need your own copy of the original Xbox disc.** The app builds the game from it, on your Mac, in about a minute.

### [⬇ Download for Mac](https://github.com/pushbackgames/cat-in-the-hat-mac-port/releases/latest/download/Cat-in-the-Hat-Mac-Port.dmg)

*Apple Silicon (M1 or newer), macOS 13 Ventura or later. About 195 MB. Signed and notarised by Apple.* All versions are on the [releases page](../../releases). Pictures and more on the [website](https://pushbackgames.com/cat-in-the-hat/).

[![Watch the trailer](https://img.youtube.com/vi/PazkwLWt7jc/maxresdefault.jpg)](https://youtu.be/PazkwLWt7jc)

---

## Quick answers

**Can I play The Cat in the Hat (2003 Xbox game) on a Mac?**
Yes. This free app runs the game natively on Apple Silicon Macs (M1 or newer, macOS 13 or later). You need your own copy of the Xbox disc.

**Which Macs does it run on?**
Apple Silicon Macs (M1 or newer) running macOS 13 Ventura or later. Intel Macs are not supported in this release.

**Do I need the original game?**
Yes. You need your own disc image of the Xbox version of the game. The app contains no part of the game. It recompiles the game from your disc into a native Mac app.

**Is it free?**
Yes, and it stays free.

**How do I install it?**
Download the app, drag it to Applications, open it, and add your Xbox disc image. The app builds the game in about a minute. Full steps are below.

---

## Xbox, 2003 vs this port

![Trouble Bath on the Xbox in 4:3, and in this port in widescreen with HD textures](docs/images/before-after.jpg)

![A close-up of the Cat: the Xbox's blurry textures on the left, sharp HD textures on the right](docs/images/closeup.jpg)

## What you get

- **Sharp picture.** Up to 4x the Xbox's resolution, sharp on Retina screens.
- **True widescreen.** The camera shows more at the sides, and the menus and HUD stay in proportion.
- **Better lighting.** Soft shadows, ambient shading, a light glow, and rippling water in Trouble Bath.
- **HD textures.** An optional 1.4 GB download inside the app, switched on automatically.
- **Any controller.** DualSense, DualShock 4, Xbox and Switch Pro pads, over USB or Bluetooth, or the keyboard.
- **Picked for your Mac.** Three looks, Original, Recommended and Maximum, with Recommended set for the Mac you have.
- **Mac comforts.** The company logos are skipped, the game pauses when you switch to another app, and your saves stay on your Mac.

![The app: adding your disc, the optional HD textures, and the Play screen](docs/images/app.jpg)

## How to set it up

1. **Download** the disk image above, open it, and drag the app into Applications.
2. **Open the app.** If macOS asks whether to open something downloaded from the internet, click **Open**.
3. **Add your disc.** Drag your Xbox disc image (`.iso`, or a `.zip` holding one) or the game's folder onto the app's window. The app checks it's the right disc, then builds the game. This takes about a minute.
4. **Get HD (optional).** Click **Download HD** for the HD textures (1.4 GB), or **Play now** to start straight away. You can play while it downloads.
5. **Press Play.**

After that, just open the app and press Play.

## What you need

| | |
|---|---|
| **Mac** | Apple Silicon (M1 or newer), macOS 13 Ventura or later |
| **Game** | Your own disc image of *The Cat in the Hat* for the **original Xbox** (`.iso`, about 1.7 GB) |
| **Space** | About 5 GB |
| **Internet** | Only for two things: the optional HD download, and a once-a-day check for a newer version of the app. The check sends the app's version, your macOS version number and whether the game has been built, nothing else, and can be turned off in About. The game itself never goes online. Details: [privacy](https://pushbackgames.com/privacy/) |
| **Controller** | Recommended, but not required |

## Good to know

- The app starts a new game with its own saves.
- Everything is on the app's first screen: **Look** (Original, Recommended or Maximum), **HD textures**, **Controller**, and **Settings** for everything else.
- The game's movies play in their original quality.
- **Option+Enter** (or **Cmd+Enter**) toggles full screen, and **F9** shows the frame rate.
- If the game ever quits unexpectedly, the app says so the next time you open it, and **Report it** copies the details for a bug report. Nothing is sent by itself.

## Pictures

![Toyland, Trouble Bath and the jungle world](docs/images/gallery-1.jpg)
![A musical bonus level, the freezer and the washing machine](docs/images/gallery-2.jpg)

## Questions

**Where do I get a disc image?**
Make it from your own disc. This project doesn't provide the game and won't link to copies of it.

**The app says it doesn't recognise my disc.**
So far it knows one version of the disc. [Open a "My disc isn't recognised" issue](../../issues/new/choose) with what the app shows. Adding a version is usually quick.

**Does the PC or PlayStation 2 version work?**
No. Those are different games. This port needs the original Xbox version.

**Intel Macs? Windows? Linux?**
Not in this release. It's built and tested on Apple Silicon Macs only.

**Is it safe to open?**
Yes. The app is signed with a Developer ID and notarised by Apple, so macOS opens it normally. It never uploads your files or what you do.

**Something looks or sounds wrong.**
Press **F11** while it's on screen, then [open a bug report](../../issues/new/choose) and attach the files it saves.

## How it works

The game isn't emulated. The app carries [Recompose](https://github.com/Joshspeakman/recompose), a static recompiler for original Xbox games. The first time you open the app, it translates the game's program from your disc into native Apple Silicon code and builds it on your Mac. The graphics run on Metal (through Vulkan and MoltenVK), and the game's sound is mixed on the Mac with the Xbox's own 3D-sound arithmetic.

## Android (experimental)

An experimental Android bring-up is in development, with on-device game
building, touch controls with editable layouts, adaptive quality and a
diagnostic FPS benchmark. It is not yet a verified release and has not been
tested on a physical Android device. See [docs/android.md](docs/android.md).

## Helping out

Testing other versions of the disc and reporting bugs helps the most. See [CONTRIBUTING.md](CONTRIBUTING.md). If you like it, a ⭐ helps other Mac players find it.

## Credits and licence

Built with [Recompose](https://github.com/Joshspeakman/recompose) by [Joshspeakman](https://github.com/Joshspeakman), which is licensed under GPL-3.0; the app carries its licence and notices. The HD textures were made with open upscaling models, whose authors and licences are listed in [CREDITS.md](CREDITS.md).

This port's own code (the recompiler configuration, runtime, Mac/Metal layer, patches and build scripts) is published here under GPL-3.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE) for details on what the license covers. The GPL-3.0 license does NOT cover the original game, the recompiled game code or any disc assets, which remain with their respective rights holders.

*The Cat in the Hat*, its characters and the game belong to their respective owners. This project is not affiliated with or endorsed by them.
