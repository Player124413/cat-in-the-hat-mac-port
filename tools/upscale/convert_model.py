#!/usr/bin/env python3
"""Convert one PyTorch .pth checkpoint to .safetensors WITHOUT unpickling objects.

torch.load(..., weights_only=True) only rebuilds tensors and plain containers and
refuses any other pickled object, so a malicious checkpoint cannot run code here.
Run with `python -I` from outside the model's directory.

Usage: convert_model.py IN.pth OUT.safetensors
"""
import sys

import torch
from safetensors.torch import save_file


def flatten(sd):
    # Common wrappers used by training frameworks.
    for key in ("params_ema", "params", "state_dict", "model", "net", "generator"):
        if isinstance(sd, dict) and key in sd and isinstance(sd[key], dict):
            sd = sd[key]
            break
    out = {}
    for k, v in sd.items():
        if isinstance(v, torch.Tensor):
            out[k] = v.detach().contiguous().clone()
    return out


def main(src, dst):
    sd = torch.load(src, map_location="cpu", weights_only=True)
    sd = flatten(sd)
    if not sd:
        raise SystemExit(f"{src}: no tensors found")
    save_file(sd, dst)
    print(f"{dst}: {len(sd)} tensors")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
