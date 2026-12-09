#!/usr/bin/env python3
"""Exercise build_apk.py end to end with deterministic SDK/NDK/tool stubs.

This does not pretend to compile the engine. It runs the real project-copy,
CMake-command, build-kit, Java-command, icon, ZIP, strip, align and signing
paths, then verifies the resulting APK. It is fast, offline after Recompose
has been prepared, and catches packaging/CLI regressions in ordinary CI.

    python3 tools/android/test_build_apk_stubs.py --toolkit build/recompose-android
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PACKAGE = "org.xboxrecomp.catinthehat"
SHA1 = "c2c8aafabefb2ad671fb709f61526bfdb4868f9d"

# One dispatcher, linked under the names the build scripts invoke. Each branch
# checks the real command-line contract and creates the files the next step
# consumes. Nothing here marks an APK as a real native build.
STUB = r'''#!/usr/bin/env python3
import json, os, shutil, sys, zipfile
from pathlib import Path
name = Path(sys.argv[0]).name
args = sys.argv[1:]
log = os.environ.get("STUB_LOG")
if log:
    with open(log, "a") as f: f.write(json.dumps({"tool": name, "args": args}) + "\n")
def value(flag, default=None):
    return args[args.index(flag) + 1] if flag in args else default
def write(path, data=b"stub\n"):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
if name == "cmake":
    if "--build" in args:
        build = Path(value("-B") if "-B" in args else args[1])
        target = value("--target", "")
        if "XbSymbolDatabaseCLI" in target:
            write(build / "projects/cli/XbSymbolDatabaseCLI", b"stub xbsdb\n")
        else:
            write(build / "libmain.so", b"\x7fELFstub-main\n")
            write(build / "xboxrecomp/libpyexec.so", b"\x7fELFstub-pyexec\n")
    else:
        src, build = Path(value("-S")), Path(value("-B"))
        assert any(a == "-DANDROID_ABI=arm64-v8a" for a in args), args
        assert any(a == "-DANDROID_PLATFORM=android-30" for a in args), args
        assert any(a.startswith("-DCMAKE_TOOLCHAIN_FILE=") for a in args), args
        write(build / "build.ninja", b"# stub ninja\n")
        if src.name == "XbSymbolDatabase":
            raise SystemExit(0)
        files = [src / "src/main.c", src / "src/recomp_manual.c", src / "src/title_defaults.c"]
        gen = src / "src/recomp/gen"
        files += sorted(gen.glob("*.c"))
        entries = []
        for f in files:
            command = " ".join([
                "cc", "-Dmain=recomp_title_main", "-I" + str(src / "src"),
                "-I" + str(src / "src/recomp"), "-c", str(f), "-o", str(build / (f.name + ".o"))])
            entries.append({"directory": str(src), "file": str(f), "command": command})
        write(build / "compile_commands.json", json.dumps(entries).encode())
elif name == "javac":
    out = Path(value("-d")); assert value("--release") == "11"
    assert any(a.endswith("android.jar") for a in args)
    write(out / "org/xboxrecomp/app/RecompActivity.class", b"stub class\n")
elif name == "d8":
    assert value("--min-api") == "30"
    write(Path(value("--output")) / "classes.dex", b"dex\n035\n")
elif name == "aapt2":
    if args[0] == "compile":
        src = Path(args[-1]); out = Path(value("-o"))
        write(out / (src.parent.name + "_" + src.name + ".flat"), b"flat\n")
    elif args[0] == "link":
        base = Path(value("-o")); base.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(base, "w") as z:
            z.write(value("--manifest"), "AndroidManifest.xml")
            z.writestr("resources.arsc", b"stub resources\n")
    elif args[:2] == ["dump", "badging"]:
        print("package: name='org.xboxrecomp.catinthehat' versionCode='1' versionName='1.0'")
        print("minSdkVersion:'30'")
        print("targetSdkVersion:'34'")
        print("application-label:'The Cat in the Hat'")
    else:
        raise SystemExit("stub aapt2: unsupported " + repr(args))
elif name == "zipalign":
    if "-c" in args:
        assert args[args.index("-c") + 1:args.index("-c") + 4] == ["-P", "16", "4"]
        print("Verification successful")
    else:
        assert args[:3] == ["-P", "16", "-f"]
        shutil.copyfile(args[-2], args[-1])
elif name == "apksigner":
    if args[0] == "verify":
        print("Verifies\nVerified using v1 scheme (JAR signing): true")
    else:
        assert args[0] == "sign"
        shutil.copyfile(args[-1], value("--out"))
elif name == "keytool":
    write(value("-keystore"), b"stub keystore\n")
elif name == "llvm-strip":
    assert "--strip-debug" in args
    shutil.copyfile(args[-1], value("-o"))
else:
    raise SystemExit("stub: unsupported tool " + name)
'''


def write(path, text, executable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip())
    if executable:
        path.chmod(0o755)


def git_init(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)


def fixture(toolkit, work):
    mini = work / "toolkit"
    mini.mkdir()
    # Real scripts under test, not copies reimplemented by the test.
    # Give the real scripts the tracked-file view they use in production.
    # This is a small slice of the toolkit, not a rewritten packaging path.
    tracked = subprocess.check_output(
        ["git", "-C", str(toolkit), "ls-files", "-z", "--", "tools", "config",
         "templates/runtime", "src/hle", "scripts", "LICENSE", "android",
         "assets/icon/png/512.png"], text=False).decode().split("\0")
    for rel in filter(None, tracked):
        src = toolkit / rel
        if not src.is_file():
            continue
        dst = mini / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for rel in ("tools/android/build_apk.py", "tools/android/make_apk.py",
                "tools/android/make_kit.py", "tools/android/device_build.py",
                "tools/release/make_release.py", "tools/release/fetch_toolchain.py"):
        if not (mini / rel).is_file():
            raise ValueError(f"prepared toolkit is missing tracked file {rel}")
    for rel in ("config/releases/catinthehat.json", "assets/icon/png/512.png",
                "android/AndroidManifest.xml.in"):
        if not (mini / rel).is_file():
            raise ValueError(f"prepared toolkit is missing {rel}")
    # The Java compiler is stubbed, but use the real source sets so the glob
    # and class/dex packaging path sees the same files as a production build.
    for src in (toolkit / "android/java").rglob("*.java"):
        dst = mini / "android/java" / src.relative_to(toolkit / "android/java")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    sdl = toolkit / "third_party/SDL/android-project/app/src/main/java/org/libsdl/app"
    if sdl.is_dir():
        for src in sdl.glob("*.java"):
            dst = mini / "third_party/SDL/android-project/app/src/main/java/org/libsdl/app" / src.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    # The build script asks CMake to configure XbSymbolDatabase before it
    # builds its CLI. Its behavior is stubbed, but the real source path must exist.
    write(mini / "third_party/XbSymbolDatabase/CMakeLists.txt", "cmake_minimum_required(VERSION 3.20)\\nproject(XbSymbolDatabaseCLI C)\\n")
    title = work / "title"
    shutil.copytree(ROOT / "title/catinthehat", title)
    git_init(work)  # both toolkit and title are visible to git ls-files
    return mini, title


def tools_and_deps(work):
    sdk = work / "sdk"
    bt = sdk / "build-tools/34.0.0"
    bt.mkdir(parents=True)
    platform = sdk / "platforms/android-34"
    ndk = sdk / "ndk/27.2.12479018"
    bin_dir = work / "bin"
    bin_dir.mkdir()
    dispatcher = bin_dir / "stub-tool"
    write(dispatcher, STUB, executable=True)
    for name in ("cmake", "javac", "keytool"):
        (bin_dir / name).symlink_to(dispatcher)
    for name in ("d8", "aapt2", "zipalign", "apksigner"):
        (bt / name).symlink_to(dispatcher)
    write(platform / "android.jar", "stub android jar\n")
    write(ndk / "source.properties", "Pkg.Revision = 27.2.12479018\n")
    write(ndk / "build/cmake/android.toolchain.cmake", "# stub toolchain\n")
    prebuilt = ndk / "toolchains/llvm/prebuilt/linux-x86"
    (prebuilt / "bin").mkdir(parents=True)
    (prebuilt / "bin/llvm-strip").symlink_to(dispatcher)
    write(prebuilt / "sysroot/usr/include/stdio.h", "/* stub NDK header */\n")
    write(prebuilt / "sysroot/usr/lib/aarch64-linux-android/30/libc.so", "stub libc\n")

    deps = work / "deps"
    write(deps / "dxc/lib/libdxcompiler.so", "stub dxc\n")
    write(deps / "dxc/include/dxc/dxcapi.h", "/* stub DXC header */\n")
    write(deps / "python/prefix/lib/libpython3.14.so", "stub python\n")
    write(deps / "python/prefix/lib/python3.14/minimal.py", "# stub stdlib\n")
    write(deps / "zig/zig", "stub zig\n", executable=True)
    write(deps / "zig/lib/include/stub.h", "/* stub zig header */\n")
    write(deps / "capstone/libcapstone.so", "stub capstone\n")
    write(deps / "capstone/python/capstone/__init__.py", "# stub capstone binding\n")
    return sdk, ndk, deps, bin_dir


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    default = ROOT / "build/recompose-android"
    if not (default / "tools/android/build_apk.py").is_file():
        default = ROOT / "recompose"
    ap.add_argument("--toolkit", type=Path, default=default,
                    help="prepared Recompose tree (default: build/recompose-android or recompose)")
    ap.add_argument("--keep", action="store_true", help="keep the temporary fixture and log")
    a = ap.parse_args()
    toolkit = a.toolkit.resolve()
    if not (toolkit / "tools/android/build_apk.py").is_file():
        ap.error(f"no prepared Android toolkit at {toolkit}; run prepare_recompose.sh first")
    work = Path(tempfile.mkdtemp(prefix="cith-apk-stubs-"))
    try:
        mini, title = fixture(toolkit, work)
        sdk, ndk, deps, bin_dir = tools_and_deps(work)
        log = work / "stub-calls.jsonl"
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ["PATH"],
                   ANDROID_HOME=str(sdk), ANDROID_SDK_ROOT=str(sdk),
                   RECOMP_USER_DIR=str(work / "user"), STUB_LOG=str(log))
        out = work / "cat-in-the-hat-stub.apk"
        cmd = [sys.executable, str(mini / "tools/android/build_apk.py"),
               "--project", str(title), "--recipe", str(mini / "config/releases/catinthehat.json"),
               "--package", PACKAGE, "--label", "The Cat in the Hat", "--sdk", str(sdk),
               "--ndk", str(ndk), "--deps", str(deps), "--out", str(out)]
        print("+ " + " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True, env=env)
        subprocess.run([sys.executable, str(ROOT / "tools/android/verify_apk.py"),
                        "--apk", str(out), "--sdk", str(sdk), "--package", PACKAGE,
                        "--xbe-sha1", SHA1], check=True, env=env)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        cmake = [c for c in calls if c["tool"] == "cmake"]
        assert any("--build" in c["args"] and "main" in c["args"] for c in cmake)
        assert any("XbSymbolDatabaseCLI" in c["args"] for c in cmake)
        assert sum(c["tool"] == "aapt2" and c["args"][0] == "compile" for c in calls) == 5
        assert any(c["tool"] == "aapt2" and c["args"][0] == "link" for c in calls)
        assert any(c["tool"] == "javac" for c in calls)
        assert any(c["tool"] == "d8" for c in calls)
        assert any(c["tool"] == "llvm-strip" for c in calls)
        assert any(c["tool"] == "zipalign" and "-f" in c["args"] for c in calls)
        assert any(c["tool"] == "keytool" for c in calls)
        assert any(c["tool"] == "apksigner" and c["args"][0] == "sign" for c in calls)
        assert any(c["tool"] == "apksigner" and c["args"][0] == "verify" for c in calls)
        with zipfile.ZipFile(out) as z:
            with z.open("assets/buildkit.zip") as raw:
                with zipfile.ZipFile(raw) as kit:
                    spec = json.loads(kit.read("android-build.json"))
                    main = next(s for s in spec["title_sources"] if s["src"] == "src/main.c")
                    assert "-Dmain=recomp_title_main" in main["flags"]
        print(f"APK stub smoke test passed: {out} ({out.stat().st_size} bytes, {len(calls)} tool calls)")
        if a.keep:
            print(f"fixture kept at {work}")
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as e:
        print(f"APK stub smoke test FAILED: {e}", file=sys.stderr)
        sys.exit(1)
