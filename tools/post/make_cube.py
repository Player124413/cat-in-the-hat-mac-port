#!/usr/bin/env python3
"""Write a .cube 3D LUT for testing the post chain's grade (post_lut).

    make_cube.py out.cube [--size N] [--warm A]

--warm 0 (the default) writes the identity: the picture must come out as
it went in. A positive --warm tints toward warm (more red, less blue) by
A at full strength, which makes it easy to see the LUT is applied."""
import argparse

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--size", type=int, default=33)
ap.add_argument("--warm", type=float, default=0.0)
a = ap.parse_args()
n = a.size
with open(a.out, "w") as f:
    f.write('TITLE "%s"\n' % ("identity" if a.warm == 0 else "warm %.2f" % a.warm))
    f.write("LUT_3D_SIZE %d\n" % n)
    f.write("DOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n")
    for b in range(n):                  # red changes fastest, then green, then blue
        for g in range(n):
            for r in range(n):
                R, G, B = r / (n - 1), g / (n - 1), b / (n - 1)
                R = min(1.0, R * (1 + a.warm))
                B = B * (1 - a.warm)
                f.write("%.6f %.6f %.6f\n" % (R, G, B))
