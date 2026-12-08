"""The trailer's graphics pack, in the launcher's style (navy, cream, red, the
yellow glow), as files to drop on a Premiere timeline.

    .venv/bin/python -I tools/graphics_pack.py [--stills]

Writes promo/graphics/ (60 fps; the .mov files are ProRes 4444 with alpha):

  crt-overlay.mov        3840x2160, 4 s loop: a TV bezel around the 4:3
                         picture, scanlines, vignette, "PLAY" and an
                         "OCT 2003" date stamp. Lay it over the 2003 footage
  sweep-tags.png         3840x2160: a "2003" tag on the left, "NOW" on the
                         right, for the sweep
  pill-<name>.mov        1600x360, 2 s: a feature label pops on, holds, leaves.
                         Place it lower left
  title-<world>.mov      2400x420, 3 s: a world's name as a lower third
  stats.mov              3840x2160, 3.3 s: the stats, one line a beat
                         (148 bpm, the music's), on a dimmed panel
  shorts-template.png    1080x1920: the caption band for Shorts, TikTok, Reels
  shorts-safe-zones.png  1080x1920: where the apps' buttons cover (guide only)

With --stills (after tools/promo_capture.sh has made the pairs):

  thumbnail.png          1280x720: the YouTube thumbnail, a diagonal split
  social-preview.png     1280x640: GitHub's social preview (Settings > Social
                         preview)

Claims are only what the release does today: no "120 fps" (that needs the
120 Hz setting, off by default).
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.expanduser("~/cat-in-the-hat-port")
OUT = os.path.join(ROOT, "promo/graphics")
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FPS = 60
W, H = 3840, 2160
PAPER, CARD, INK, INK2 = (251, 246, 236), (255, 253, 248), (28, 36, 64), (74, 80, 104)
RED, TEAL, YELLOW = (212, 43, 37), (29, 115, 119), (245, 197, 66)
ROUNDED = "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"
MONO = "/System/Library/Fonts/Supplemental/Andale Mono.ttf"

PILLS = ["Widescreen", "4K", "HD textures", "Real water", "No emulator",
         "Native on Apple Silicon", "Free"]
WORLDS = ["Trouble Bath", "Freezer Burn", "Wishy Washy", "Musical Madness",
          "Quinn in Toyland", "Venus Cat-trap", "Mystical Mirror", "Boiler Bonanza"]
STATS = ["Native on Apple Silicon", "No emulator", "Widescreen 4K", "HD textures", "Free"]


def font(px, path=ROUNDED):
    return ImageFont.truetype(path, px)


def slug(s):
    return "".join(c if c.isalnum() else "-" for c in s.lower()).strip("-").replace("--", "-")


def writer(path, size):
    return subprocess.Popen(
        [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % size,
         "-r", str(FPS), "-i", "-", "-c:v", "prores_ks", "-profile:v", "4444",
         "-pix_fmt", "yuva444p10le", "-alpha_bits", "16", "-vendor", "apl0", path],
        stdin=subprocess.PIPE)


def glow(im, radius, colour, strength=1.0):
    """A soft glow of `colour` from the alpha of `im`, underneath it."""
    a = im.split()[3].filter(ImageFilter.GaussianBlur(radius))
    a = a.point(lambda v: min(255, int(v * strength)))
    g = Image.new("RGBA", im.size, colour + (0,))
    g.putalpha(a)
    return Image.alpha_composite(g, im)


def ease_out_back(t, s=1.9):
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def place(canvas_size, sprite, cx, cy, scale, alpha):
    c = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    if scale <= 0.01 or alpha <= 0.0:
        return c
    s = sprite.resize((max(1, int(sprite.width * scale)), max(1, int(sprite.height * scale))),
                      Image.LANCZOS)
    if alpha < 1:
        s.putalpha(s.split()[3].point(lambda v: int(v * alpha)))
    c.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))
    return c


# ---- the pieces ----

def pill_sprite(text, px=110):
    f = font(px)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw = d.textlength(text, font=f)
    w, h = int(tw + px * 1.3), int(px * 1.75)
    pad = 60
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((pad, pad, pad + w, pad + h), radius=h // 2, fill=INK + (240,),
                         outline=YELLOW + (255,), width=8)
    dr.text((pad + w / 2, pad + h / 2), text, font=f, fill=PAPER, anchor="mm")
    return glow(im, 26, YELLOW, 0.8)


def make_pills():
    size = (1600, 360)
    for text in PILLS:
        sp = pill_sprite(text)
        if sp.width > size[0]:
            sp = sp.resize((size[0], sp.height * size[0] // sp.width), Image.LANCZOS)
        p = writer(os.path.join(OUT, "pill-%s.mov" % slug(text)), size)
        n = 2 * FPS
        for i in range(n):
            t = i / FPS
            if t < 0.3:
                k = ease_out_back(t / 0.3)
                fr = place(size, sp, size[0] / 2, size[1] / 2, k, min(1, t / 0.12))
            elif t > 2.0 - 0.18:
                k = 1 - smooth((t - (2.0 - 0.18)) / 0.18)
                fr = place(size, sp, size[0] / 2, size[1] / 2, 0.85 + 0.15 * k, k)
            else:
                fr = place(size, sp, size[0] / 2, size[1] / 2, 1, 1)
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait()


def make_titles():
    size = (2400, 420)
    for world in WORLDS:
        base = Image.new("RGBA", size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(base)
        f, fs = font(150), font(58)
        tw = dr.textlength(world, font=f)
        bw = int(tw + 220)
        dr.rounded_rectangle((60, 120, 60 + bw, 360), radius=40, fill=INK + (235,))
        dr.rounded_rectangle((60, 120, 84, 360), radius=12, fill=YELLOW + (255,))
        dr.text((140, 60), "THE WORLDS", font=fs, fill=YELLOW + (255,))
        dr.text((140, 160), world, font=f, fill=PAPER + (255,))
        base = glow(base, 18, (0, 0, 0), 0.6)
        p = writer(os.path.join(OUT, "title-%s.mov" % slug(world)), size)
        n = 3 * FPS
        for i in range(n):
            t = i / FPS
            if t < 0.35:
                k = smooth(t / 0.35)
            elif t > 3 - 0.3:
                k = 1 - smooth((t - (3 - 0.3)) / 0.3)
            else:
                k = 1
            fr = Image.new("RGBA", size, (0, 0, 0, 0))
            if k > 0:
                s = base.copy()
                s.putalpha(s.split()[3].point(lambda v, k=k: int(v * k)))
                fr.alpha_composite(s, (int(-260 * (1 - k)), 0))
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait()


def make_stats():
    beat = 60 / 148.0
    f = font(170)
    lines = []
    for k, text in enumerate(STATS):
        im = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((W / 2, 150), text, font=f, fill=(YELLOW if text == "Free" else PAPER) + (255,),
                                anchor="mm")
        lines.append(glow(im, 14, (0, 0, 0), 0.7))
    y0 = (H - len(STATS) * 250) // 2
    n = int((len(STATS) * beat + 1.3) * FPS)
    p = writer(os.path.join(OUT, "stats.mov"), (W, H))
    for i in range(n):
        t = i / FPS
        fr = Image.new("RGBA", (W, H), INK + (int(200 * smooth(t / 0.25)),))
        for k, im in enumerate(lines):
            u = (t - k * beat) / 0.22
            if u <= 0:
                continue
            a = smooth(u)
            s = 1.0 + 0.18 * (1 - ease_out_back(min(1, u)))
            layer = place((W, 300), im, W / 2, 150, s, a)
            fr.alpha_composite(layer, (0, y0 + k * 250))
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()


def make_crt():
    # the bezel: dark plastic around a rounded 4:3 screen, 2880 wide in the middle
    x0, x1, y0, y1 = 480, 3360, 0, 2160
    bez = Image.new("RGBA", (W, H), (22, 22, 26, 255))
    hole = Image.new("L", (W, H), 0)
    ImageDraw.Draw(hole).rounded_rectangle((x0 + 70, y0 + 60, x1 - 70, y1 - 60), radius=150, fill=255)
    hole = hole.filter(ImageFilter.GaussianBlur(6))
    shade = np.zeros((H, W), np.float32)
    shade += np.linspace(1.15, 0.75, H)[:, None]
    b = np.asarray(bez, np.float32)
    b[..., :3] *= shade[..., None]
    b[..., 3] = 255 - np.asarray(hole, np.float32)
    # inner glass: vignette and scanlines, as alpha darkening
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = ((xx - W / 2) / 1440) ** 2 + ((yy - H / 2) / 1080) ** 2
    vig = np.clip((r - 0.45) * 0.55, 0, 0.6)
    scan = np.where((yy.astype(int) % 9) < 3, 0.22, 0.0)
    dark = np.clip(vig + scan, 0, 0.8) * (np.asarray(hole, np.float32) / 255)
    glass = np.zeros((H, W, 4), np.float32)
    glass[..., 3] = dark * 255
    out = glass.copy()
    a_b = b[..., 3:4] / 255
    out[..., :3] = b[..., :3] * a_b + glass[..., :3] * (1 - a_b)
    out[..., 3] = np.clip(b[..., 3] + glass[..., 3] * (1 - a_b[..., 0]), 0, 255)
    base = Image.fromarray(out.astype(np.uint8), "RGBA")
    osd = font(96, MONO)
    p = writer(os.path.join(OUT, "crt-overlay.mov"), (W, H))
    for i in range(4 * FPS):
        t = i / FPS
        fr = base.copy()
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        if (t % 1.0) < 0.7:
            dr.polygon([(x0 + 230, 230), (x0 + 230, 330), (x0 + 320, 280)], fill=(255, 255, 255, 235))
            dr.text((x0 + 360, 228), "PLAY", font=osd, fill=(255, 255, 255, 235))
        dr.text((x1 - 830, H - 330), "OCT 2003", font=osd, fill=(255, 255, 255, 235))
        dr.text((x1 - 830, H - 225), " 7:42 PM", font=osd, fill=(255, 255, 255, 235))
        layer = glow(layer, 5, (255, 255, 255), 0.5)
        fr.alpha_composite(layer)
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()


def tag(text, colour, fill_text):
    f = font(120)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w = int(d.textlength(text, font=f) + 130)
    im = Image.new("RGBA", (w + 80, 280), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((40, 40, 40 + w, 240), radius=100, fill=colour + (240,))
    ImageDraw.Draw(im).text((40 + w / 2, 140), text, font=f, fill=fill_text, anchor="mm")
    return glow(im, 16, (0, 0, 0), 0.6)


def make_tags():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a, b = tag("2003", INK, PAPER), tag("NOW", YELLOW, INK)
    im.alpha_composite(a, (120, 110))
    im.alpha_composite(b, (W - 120 - b.width, 110))
    im.save(os.path.join(OUT, "sweep-tags.png"))


def make_shorts():
    w, h = 1080, 1920
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rectangle((0, 0, w, 420), fill=INK + (255,))
    dr.rectangle((0, 420, w, 432), fill=YELLOW + (255,))
    dr.text((w / 2, 200), "Remember this game?", font=font(78), fill=PAPER, anchor="mm")
    dr.text((w / 2, 300), "(your caption here)", font=font(40), fill=YELLOW, anchor="mm")
    dr.text((w / 2, h - 470), "pushbackgames.com/cat-in-the-hat", font=font(40), fill=PAPER + (230,),
            anchor="mm")
    im.save(os.path.join(OUT, "shorts-template.png"))
    g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(g)
    red = (255, 0, 0, 90)
    dr.rectangle((0, 0, w, 210), fill=red)              # status bar, top buttons
    dr.rectangle((w - 190, 700, w, h - 380), fill=red)  # like / comment / share column
    dr.rectangle((0, h - 380, w, h), fill=red)          # caption, sound, nav
    dr.text((40, 230), "Guide only: keep text out of the red", font=font(34), fill=(255, 255, 255, 230))
    g.save(os.path.join(OUT, "shorts-safe-zones.png"))


def split(old, new, size, angle_shift):
    """old (2003) on the left, new on the right, cut on a slanted yellow line."""
    w, h = size
    o = old.resize(size, Image.LANCZOS).convert("RGB")
    n = new.resize(size, Image.LANCZOS).convert("RGB")
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon([(w / 2 + angle_shift, 0), (w, 0), (w, h), (w / 2 - angle_shift, h)], fill=255)
    im = Image.composite(n, o, mask).convert("RGBA")
    line = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(line).line([(w / 2 + angle_shift, -10), (w / 2 - angle_shift, h + 10)], fill=YELLOW + (255,),
                              width=max(6, w // 160))
    return Image.alpha_composite(im, glow(line, w // 90, YELLOW, 1.2))


def old_4k(pair_png):
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from promo_video import old_frame
    return Image.fromarray(old_frame(pair_png, crt=True)).crop((480, 0, 3360, 2160))


def make_stills():
    base = os.path.join(ROOT, "promo")
    old = old_4k(os.path.join(base, "pairs/S01-trouble-bath-hero-2003.png"))
    new = Image.open(os.path.join(base, "stills/S01-trouble-bath-hero.png")).crop((480, 0, 3360, 2160))
    # thumbnail 16:9 from the middle of both, so the halves are the same place
    t = split(old.crop((0, 270, 2880, 1890)), new.crop((0, 270, 2880, 1890)), (1280, 720), 90)
    a, b = tag("2003", INK, PAPER), tag("NOW", YELLOW, INK)
    t.alpha_composite(a.resize((a.width * 2 // 5, a.height * 2 // 5), Image.LANCZOS), (24, 20))
    bb = b.resize((b.width * 2 // 5, b.height * 2 // 5), Image.LANCZOS)
    t.alpha_composite(bb, (1280 - 24 - bb.width, 20))
    band = Image.new("RGBA", (1280, 150), INK + (225,))
    ImageDraw.Draw(band).text((640, 75), "NOW NATIVE ON MAC", font=font(84), fill=PAPER, anchor="mm")
    t.alpha_composite(band, (0, 570))
    t.convert("RGB").save(os.path.join(OUT, "thumbnail.png"))
    # GitHub social preview: logo over the split
    s = split(old.crop((0, 300, 2880, 1740)), new.crop((0, 300, 2880, 1740)), (1280, 640), 70)
    s.alpha_composite(Image.new("RGBA", s.size, INK + (110,)))
    logo = Image.open(os.path.join(ROOT, "docs/design-refs/launcher-v1/assets/logo.png")).convert("RGBA")
    lw = 760
    logo = logo.resize((lw, logo.height * lw // logo.width), Image.LANCZOS)
    s.alpha_composite(glow(logo, 18, (0, 0, 0), 0.9), ((1280 - lw) // 2, 120))
    ImageDraw.Draw(s).text((640, 520), "Native on Apple Silicon Macs. Bring your own disc.", font=font(38),
                           fill=PAPER, anchor="mm")
    s.convert("RGB").save(os.path.join(OUT, "social-preview.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    if "--stills" in sys.argv:
        make_stills()
        print("thumbnail.png, social-preview.png")
        return
    make_tags()
    make_shorts()
    make_pills()
    make_titles()
    make_stats()
    make_crt()
    print("written to", OUT)


if __name__ == "__main__":
    main()
