#!/usr/bin/env python3
"""Batch 4x upscaler for the Cat in the Hat HD texture pack (offline, local only).

Engine: PyTorch (MPS backend on Apple Silicon) + spandrel (chaiNNer's model loader).

  upscale.py -m pbrify-v4 IN_DIR OUT_DIR            # all PNGs under IN_DIR, recursive
  upscale.py -m remacri a.png b.png -o OUT_DIR       # explicit files
  upscale.py --list                                  # installed models

Behaviour
  * Names are preserved: IN_DIR/x/y.png -> OUT_DIR/x/y.png (names are the pack's
    content keys).  Files whose output already exists are skipped (--force redoes).
  * Tiled inference: the image is padded by --pad pixels of context (reflect, or
    wrap for tileable textures), cut into --tile sized cores, each core is run with
    its context and only the core of the result is kept, so there are no tile seams.
  * --wrap auto|on|off: tileable textures are wrap-padded before upscaling so the
    result still tiles.  'auto' tests whether opposite edges continue each other.
  * Alpha: if a PNG has a non-opaque alpha channel, colour is first "edge bled"
    (transparent pixels get the colour of the nearest opaque ones, so no dark or
    stray fringes), RGB is upscaled, alpha is upscaled as its own grey image, then
    they are recombined (straight, not premultiplied).  --alpha auto (default)
    uses 'contour' for near-binary (1-bit, cut-out) alpha: Lanczos then a contrast
    curve around 50%, giving smooth hard edges instead of the model's staircase;
    and 'lanczos' for soft alpha.  --alpha model runs alpha through the model.
    --bleed-below N treats alpha < N as unknown colour (colour-key fringe).
  * Deterministic: fp32, fixed processing order, no random ops.  Re-running gives
    byte-identical PNGs on the same machine and library versions.
  * --duty 0.6 makes the job rest 40% of the time so the GPU stays shared.

Model files are .safetensors only (fetch_models.sh converts .pth with
weights_only=True); a .pth given on the command line is loaded with
weights_only=True too, never with full unpickling.
"""
import argparse
import os
import sys
import time

import numpy as np
import torch
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models")


# --------------------------------------------------------------------------- model
def model_path(name):
    if os.path.isfile(name):
        return name
    p = os.path.join(MODELS, name, name + ".safetensors")
    if os.path.isfile(p):
        return p
    raise SystemExit(f"model '{name}' not found (looked for {p}); see --list")


def list_models():
    out = []
    if os.path.isdir(MODELS):
        for d in sorted(os.listdir(MODELS)):
            if os.path.isfile(os.path.join(MODELS, d, d + ".safetensors")):
                out.append(d)
    return out


def pick_device(want):
    if want != "auto":
        return torch.device(want)
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class Upscaler:
    def __init__(self, name, device="auto", tile=256, pad=24):
        from spandrel import ModelLoader

        path = model_path(name)
        self.device = pick_device(device)
        if path.endswith(".pth"):
            sd = torch.load(path, map_location="cpu", weights_only=True)
            desc = ModelLoader().load_from_state_dict(sd)
        else:
            desc = ModelLoader().load_from_file(path)
        if desc.input_channels != 3 or desc.output_channels != 3:
            raise SystemExit(f"{name}: expected an RGB->RGB model")
        self.name = name
        self.scale = desc.scale
        self.arch = desc.architecture.name
        self.min_size = max(16, desc.size_requirements.minimum)
        self.model = desc.model.eval().to(self.device).float()
        self.tile = tile
        self.pad = pad
        self.busy = 0.0  # seconds spent in inference (for timing)
        self.peak = 0  # peak MPS driver memory, bytes

    @torch.inference_mode()
    def _run(self, x):
        """x: float32 HxWx3 in [0,1] numpy -> (sH)x(sW)x3 numpy."""
        t = torch.from_numpy(np.ascontiguousarray(x.transpose(2, 0, 1)))[None].to(self.device)
        y = self.model(t)
        y = y.clamp_(0, 1)[0].permute(1, 2, 0).to("cpu").numpy()
        return y

    def upscale_rgb(self, rgb, wrap=False, duty=1.0):
        """rgb: uint8 HxWx3.  Returns uint8 (sH)x(sW)x3."""
        h, w, _ = rgb.shape
        s, p, T = self.scale, self.pad, self.tile
        x = rgb.astype(np.float32) / 255.0
        mode = "wrap" if wrap else "reflect"
        pp = p if min(h, w) > 1 else 0
        xp = np.pad(x, ((pp, pp), (pp, pp), (0, 0)), mode=mode)  # numpy repeats if pad > size
        out = np.zeros((h * s, w * s, 3), np.float32)
        for y0 in range(0, h, T):
            for x0 in range(0, w, T):
                y1, x1 = min(y0 + T, h), min(x0 + T, w)
                tile = xp[y0 : y1 + 2 * pp, x0 : x1 + 2 * pp]
                # some arches need a minimum size; edge-pad and crop back
                th, tw = tile.shape[:2]
                eh, ew = max(0, self.min_size - th), max(0, self.min_size - tw)
                if eh or ew:
                    tile = np.pad(tile, ((0, eh), (0, ew), (0, 0)), mode="edge")
                t0 = time.perf_counter()
                r = self._run(tile)
                dt = time.perf_counter() - t0
                self.busy += dt
                if self.device.type == "mps":
                    self.peak = max(self.peak, torch.mps.driver_allocated_memory())
                r = r[pp * s : (pp + y1 - y0) * s, pp * s : (pp + x1 - x0) * s]
                out[y0 * s : y1 * s, x0 * s : x1 * s] = r
                if duty < 1.0:
                    time.sleep(dt * (1.0 - duty) / duty)
        return np.clip(np.rint(out * 255.0), 0, 255).astype(np.uint8)

    def upscale_grey(self, a, wrap=False, duty=1.0):
        rgb = np.repeat(a[:, :, None], 3, axis=2)
        r = self.upscale_rgb(rgb, wrap, duty).astype(np.float32)
        return np.clip(np.rint(r.mean(axis=2)), 0, 255).astype(np.uint8)


# --------------------------------------------------------------------- image helpers
def is_tileable(rgb, thresh=1.6):
    """Heuristic: opposite edges continue each other about as well as neighbouring
    interior rows/columns do."""
    a = rgb.astype(np.float32)
    h, w = a.shape[:2]
    if h < 8 or w < 8:
        return False
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    if border.std(axis=0).max() < 3.0:
        return False  # flat border (letterbox, plain background): wrapping is moot
    edge_v = np.abs(a[0] - a[-1]).mean()
    edge_h = np.abs(a[:, 0] - a[:, -1]).mean()
    inner_v = np.abs(np.diff(a, axis=0)).mean()
    inner_h = np.abs(np.diff(a, axis=1)).mean()
    eps = 1.0
    return edge_v <= thresh * inner_v + eps and edge_h <= thresh * inner_h + eps


def edge_bleed(rgb, alpha, wrap=False, iters=None):
    """Fill colour under transparent pixels from nearby opaque ones (push outward
    by repeated averaging of known neighbours).  Opaque pixels are unchanged."""
    known = alpha > 0
    if known.all() or not known.any():
        return rgb
    c = rgb.astype(np.float32) * known[..., None]
    k = known.astype(np.float32)
    h, w = k.shape
    iters = iters or (max(h, w))
    mode = "wrap" if wrap else "edge"
    for _ in range(iters):
        cp = np.pad(c, ((1, 1), (1, 1), (0, 0)), mode=mode)
        kp = np.pad(k, ((1, 1), (1, 1)), mode=mode)
        sc = np.zeros_like(c)
        sk = np.zeros_like(k)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                if dy == 1 and dx == 1:
                    continue
                sc += cp[dy : dy + h, dx : dx + w]
                sk += kp[dy : dy + h, dx : dx + w]
        new = (k == 0) & (sk > 0)
        if not new.any():
            break
        c[new] = sc[new] / sk[new][:, None]
        k[new] = 1.0
        if k.all():
            break
    out = c
    out[k == 0] = 0
    res = np.clip(np.rint(out), 0, 255).astype(np.uint8)
    res[known] = rgb[known]
    return res


def load_png(path):
    im = Image.open(path)
    im.load()
    has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
    im = im.convert("RGBA" if has_alpha else "RGB")
    a = np.asarray(im)
    if has_alpha:
        rgb, alpha = a[..., :3].copy(), a[..., 3].copy()
        if alpha.min() == 255:
            alpha = None
    else:
        rgb, alpha = a.copy(), None
    return rgb, alpha


def save_png(path, rgb, alpha=None):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    arr = rgb if alpha is None else np.dstack([rgb, alpha])
    im = Image.fromarray(arr, "RGB" if alpha is None else "RGBA")
    tmp = path + ".tmp.png"
    im.save(tmp, compress_level=6)
    os.replace(tmp, path)


def lanczos(arr, s):
    mode = "L" if arr.ndim == 2 else "RGB"
    im = Image.fromarray(arr, mode)
    return np.asarray(im.resize((im.width * s, im.height * s), Image.LANCZOS))


def is_cutout(alpha, frac=0.95):
    """Near-binary alpha (palette cut-outs): almost every pixel fully on or off."""
    return np.mean((alpha <= 8) | (alpha >= 247)) >= frac


def alpha_contour(alpha, s, wrap=False, k=3.0):
    """Upscale a cut-out mask: Lanczos (on a padded copy so edges behave), then a
    contrast curve around 50% that turns the soft ramp into a ~1-2 px anti-aliased
    contour.  Gives smooth curves instead of the source's pixel staircase."""
    p = 4
    ap = np.pad(alpha, p, mode="wrap" if wrap else "edge")
    big = lanczos(ap, s).astype(np.float32)[p * s : -p * s, p * s : -p * s]
    return np.clip(np.rint((big - 127.5) * k + 127.5), 0, 255).astype(np.uint8)


def process(up, src, dst, wrap="auto", alpha_mode="auto", duty=1.0, bleed_below=1):
    rgb, alpha = load_png(src)
    if wrap == "auto":
        tileable = is_tileable(rgb)
        if alpha is not None:
            border = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
            if border.max() == 0:
                tileable = False  # sprite/atlas with an empty border: never wrap
    else:
        tileable = wrap == "on"
    if alpha is not None:
        rgb = edge_bleed(rgb, (alpha >= bleed_below).astype(np.uint8) * 255, wrap=tileable)
    out = up.upscale_rgb(rgb, wrap=tileable, duty=duty)
    a_out = None
    if alpha is not None:
        mode = alpha_mode
        if mode == "auto":
            mode = "contour" if is_cutout(alpha) else "lanczos"
        if mode == "model":
            a_out = up.upscale_grey(alpha, wrap=tileable, duty=duty)
        elif mode == "contour":
            a_out = alpha_contour(alpha, up.scale, tileable)
        else:
            ap = np.pad(alpha, 4, mode="wrap" if tileable else "edge")
            a_out = lanczos(ap, up.scale)[4 * up.scale : -4 * up.scale, 4 * up.scale : -4 * up.scale]
    save_png(dst, out, a_out)
    if up.device.type == "mps":
        torch.mps.empty_cache()
    return tileable, alpha is not None, rgb.shape[0] * rgb.shape[1]


def collect(inputs, out_dir):
    pairs = []
    for i in inputs:
        if os.path.isdir(i):
            for root, _, files in os.walk(i):
                for f in sorted(files):
                    if f.lower().endswith(".png") and not f.endswith(".tmp.png"):
                        sp = os.path.join(root, f)
                        pairs.append((sp, os.path.join(out_dir, os.path.relpath(sp, i))))
        else:
            pairs.append((i, os.path.join(out_dir, os.path.basename(i))))
    pairs.sort()
    return pairs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="*", help="PNG files or folders (last positional is OUT_DIR unless -o)")
    ap.add_argument("-m", "--model", help="model id (see --list) or .safetensors path")
    ap.add_argument("-o", "--out", help="output folder")
    ap.add_argument("--tile", type=int, default=256, help="tile core size in input pixels (default 256)")
    ap.add_argument("--pad", type=int, default=24, help="context pixels around each tile (default 24)")
    ap.add_argument("--wrap", choices=["auto", "on", "off"], default="auto")
    ap.add_argument("--alpha", choices=["auto", "contour", "lanczos", "model"], default="auto",
                    help="auto: contour for near-binary cut-outs, lanczos for soft alpha")
    ap.add_argument("--bleed-below", type=int, default=1,
                    help="recolour pixels with alpha below this from opaque neighbours (default 1 = only "
                         "fully transparent; e.g. 128 also removes colour-key fringes from soft edges)")
    ap.add_argument("--device", default="auto", help="auto|mps|cpu")
    ap.add_argument("--duty", type=float, default=1.0, help="fraction of time the GPU is busy (0.1-1)")
    ap.add_argument("--force", action="store_true", help="redo files that already exist")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        print("\n".join(list_models()))
        return
    if not a.model:
        ap.error("-m/--model is required")
    ins = list(a.inputs)
    out = a.out
    if out is None:
        if len(ins) < 2:
            ap.error("give IN... OUT_DIR or -o OUT_DIR")
        out = ins.pop()
    pairs = collect(ins, out)
    todo = [(s, d) for s, d in pairs if a.force or not os.path.exists(d)]
    print(f"{len(pairs)} inputs, {len(pairs) - len(todo)} already done, {len(todo)} to do", flush=True)
    if not todo:
        return
    torch.manual_seed(0)
    up = Upscaler(a.model, a.device, a.tile, a.pad)
    print(f"model {a.model} ({up.arch}, x{up.scale}) on {up.device}", flush=True)
    px = 0
    t0 = time.perf_counter()
    for n, (s, d) in enumerate(todo, 1):
        b0 = up.busy
        tl, al, p = process(up, s, d, a.wrap, a.alpha, max(0.05, min(1.0, a.duty)), a.bleed_below)
        px += p
        print(f"[{n}/{len(todo)}] {os.path.relpath(d, out)}{' tileable' if tl else ''}{' alpha' if al else ''} ({up.busy - b0:.1f}s)", flush=True)
    wall = time.perf_counter() - t0
    mp = px / 1e6
    print(f"done: {mp:.2f} input MP, inference {up.busy:.1f}s ({up.busy / mp:.1f} s/MP), wall {wall:.1f}s, "
          f"peak GPU {up.peak / 2**30:.2f} GiB")


if __name__ == "__main__":
    main()
