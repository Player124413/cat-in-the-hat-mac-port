# Turns recompose/src/d3d/d3d8_post.hlsl into d3d8_post_hlsl.h: one C string,
# kPostSource, which d3d8_post.c compiles once per pass. The renderer's other
# passes keep their HLSL inline in the .c file; this one is long enough to
# want its own file. Run it after every edit of the .hlsl:
#
#   python3 -I tools/post/gen_hlsl_header.py \
#       recompose/src/d3d/d3d8_post.hlsl recompose/src/d3d/d3d8_post_hlsl.h
#
# tools/post/dxc_check.sh compiles every pass and variant offline first.
import sys


def main(src, dst):
    with open(src, "r", encoding="utf-8") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = [
        "/* Generated from d3d8_post.hlsl by tools/post/gen_hlsl_header.py in the",
        " * Cat in the Hat port; edit the .hlsl, not this. */",
        "static const char kPostSource[] =",
    ]
    for line in lines:
        esc = line.replace("\\", "\\\\").replace('"', '\\"')
        out.append('    "%s\\n"' % esc)
    out[-1] += ";"
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
