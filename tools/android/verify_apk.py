#!/usr/bin/env python3
"""Verify a self-building Android APK without a device or a game.

Checks the ZIP layout and on-device build kit, then delegates alignment,
signature and manifest checks to the Android SDK. The same checker runs in CI
and in test_build_apk_stubs.py; the latter supplies SDK tools that implement
only these commands, so a packaging regression fails even without an NDK.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

LIBS = {
    "libmain.so", "libpyexec.so", "libpython3.14.so", "libcapstone.so",
    "libzig.so", "libxbsdbcli.so", "libdxcompiler.so",
}
KIT_FILES = {
    "android-build.json", "recipe/CMakeLists.txt", "recipe/src/main.c",
    "toolkit/tools/android/device_build.py", "toolkit/scripts/recompile.py",
    "sysroot/usr/include/stdio.h",
}
FORBIDDEN_SUFFIXES = (
    ".xbe", ".iso", ".xiso", ".xmv", ".dds", ".wav", ".xpr",
    ".bik", ".wma", ".mp3", ".pak", ".bin",
)


def run(cmd):
    print("+ " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


def sdk_tools(sdk, name):
    found = sorted(Path(sdk, "build-tools").glob("*/" + name))
    if not found:
        raise ValueError(f"no {name} under {sdk}/build-tools")
    return found[-1]


def check_zip(apk, expected_sha1):
    with zipfile.ZipFile(apk) as z:
        names = set(z.namelist())
        required = {"classes.dex", "AndroidManifest.xml", "assets/buildkit.zip"}
        required |= {"lib/arm64-v8a/" + lib for lib in LIBS}
        missing = required - names
        if missing:
            raise ValueError("APK is missing: " + ", ".join(sorted(missing)))
        forbidden = [n for n in names if n.lower().endswith(FORBIDDEN_SUFFIXES)]
        if forbidden:
            raise ValueError("APK contains game data: " + ", ".join(forbidden))
        with z.open("assets/buildkit.zip") as raw:
            with zipfile.ZipFile(raw) as kit:
                knames = set(kit.namelist())
                missing = KIT_FILES - knames
                if missing:
                    raise ValueError("build kit is missing: " + ", ".join(sorted(missing)))
                forbidden = [n for n in knames if n.lower().endswith(FORBIDDEN_SUFFIXES)]
                if forbidden:
                    raise ValueError("build kit contains game data: " + ", ".join(forbidden))
                lifted = [n for n in knames if n.startswith("recipe/src/recomp/gen/")
                          and n.endswith(".c")]
                if lifted:
                    raise ValueError("build kit contains lifted game code: " + ", ".join(lifted))
                spec = json.loads(kit.read("android-build.json"))
                if not spec.get("title_sources"):
                    raise ValueError("build kit has no title sources")
                main = next((s for s in spec["title_sources"] if s["src"] == "src/main.c"), None)
                if not main or "-Dmain=recomp_title_main" not in main["flags"]:
                    raise ValueError("title main.c was not compiled as recomp_title_main")
                images = spec.get("images") or []
                hashes = {i.get("sha1") for i in images}
                if expected_sha1 and expected_sha1 not in hashes:
                    raise ValueError("build kit does not contain the expected disc SHA-1")
    print(f"verify_apk: ZIP and build kit OK ({apk.stat().st_size} bytes)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apk", required=True)
    ap.add_argument("--sdk", default=os.environ.get("ANDROID_HOME"))
    ap.add_argument("--package", required=True)
    ap.add_argument("--xbe-sha1", default="")
    a = ap.parse_args()
    if not a.sdk:
        ap.error("give --sdk or set ANDROID_HOME")
    apk = Path(a.apk).resolve()
    check_zip(apk, a.xbe_sha1)
    run([sdk_tools(a.sdk, "zipalign"), "-c", "-P", "16", "4", apk])
    run([sdk_tools(a.sdk, "apksigner"), "verify", "--verbose", "--print-certs", apk])
    badging = subprocess.check_output(
        [str(sdk_tools(a.sdk, "aapt2")), "dump", "badging", str(apk)], text=True)
    if f"package: name='{a.package}'" not in badging:
        raise ValueError(f"manifest does not name package {a.package}")
    min_sdk = re.search(r"^minSdkVersion:'([^']+)'", badging, re.MULTILINE)
    if not min_sdk or min_sdk.group(1) != "30":
        raise ValueError("manifest minimum SDK is not 30; aapt2 reported:\n" + badging)
    target_sdk = re.search(r"^targetSdkVersion:'([^']+)'", badging, re.MULTILINE)
    if not target_sdk or target_sdk.group(1) != "34":
        raise ValueError("manifest target SDK is not 34; aapt2 reported:\n" + badging)
    if "application-label:'The Cat in the Hat'" not in badging:
        raise ValueError("manifest does not contain the expected application label")
    print("verify_apk: alignment, signature and manifest OK")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as e:
        message = str(e).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"verify_apk: {e}", file=sys.stderr)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error title=APK verification failed::{message}", file=sys.stderr)
        sys.exit(1)
