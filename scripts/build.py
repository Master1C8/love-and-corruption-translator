"""Build local Windows and macOS launcher ZIPs; no game assets are included."""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "vendor" / "coc2"
GAME = ROOT / "src" / "games" / "love-and-corruption"
BUILD = ROOT / ".build"
DIST = ROOT / "dist"
APP = "Love and Corruption Translator"
VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()
LOCK = json.loads((ROOT / "scripts" / "runtime-lock.json").read_text(encoding="utf-8"))
ICON = ROOT / "assets" / "launcher-icon.png"


def sha256(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def runtime_archive(platform: str) -> Path:
    config = LOCK[platform]
    name = Path(urllib.parse.unquote(urllib.parse.urlsplit(config["url"]).path)).name
    cache = BUILD / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / name
    if archive.is_file() and sha256(archive) == config["sha256"]:
        return archive
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as download:
        temporary = Path(download.name)
        try:
            with urllib.request.urlopen(config["url"], timeout=60) as response:
                shutil.copyfileobj(response, download)
            download.flush()
            if sha256(temporary) != config["sha256"]:
                raise ValueError(f"Runtime SHA-256 mismatch for {name}")
            temporary.replace(archive)
        finally:
            temporary.unlink(missing_ok=True)
    return archive


def bundle_assets(resources: Path):
    resources.mkdir(parents=True, exist_ok=True)
    for file in ("local_service.py", "openai-compatible.json"):
        shutil.copy2(BASE / "src" / file, resources)
    for file in ("launch.py", "game_download.py"):
        shutil.copy2(ROOT / "launcher" / file, resources)
    shutil.copy2(BASE / "LICENSE", resources / "LICENSE-CoC2.txt")
    manifest = json.loads((GAME / "game.json").read_text(encoding="utf-8"))
    payload = json.dumps(manifest, ensure_ascii=True)
    config = f"window.VNRevivalGameConfig = Object.freeze({payload});"
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        generated = Path(tmp)
        for name in ("languages", "openai-config"):
            script = {"languages": "generate-languages-js.py", "openai-config": "generate-openai-config.py"}[name]
            source = {"languages": "languages.json", "openai-config": "openai-compatible.json"}[name]
            subprocess.run([sys.executable, str(BASE / "scripts" / script),
                            str(BASE / "src" / source), str(generated / f"{name}.js")], check=True)
        sources = [
            BASE / "src" / "translation-core.js", generated / "languages.js",
            generated / "openai-config.js", BASE / "src" / "providers.js",
            GAME / "adapter.js", BASE / "src" / "interface-presets.js", BASE / "src" / "panel-view.js",
        ]
        bundle = [config] + [path.read_text(encoding="utf-8") for path in sources]
    layout = (GAME / "layout.js").read_text(encoding="utf-8")
    layout_css = (GAME / "layout.css").read_text(encoding="utf-8")
    arrows = base64.b64encode((ROOT / "assets" / "navigation-arrows.ttf").read_bytes()).decode("ascii")
    layout_css = layout_css.replace("__NAVIGATION_ARROW_FONT__", arrows)
    bundle.append(layout.replace("__GAME_LAYOUT_CSS__", json.dumps(layout_css)))
    runtime = (BASE / "src" / "translator-runtime.js").read_text(encoding="utf-8")
    bundle.append(runtime.replace("__VERSION__", VERSION))
    subprocess.run([sys.executable, ROOT / "scripts/check_discord.py", BASE / "src/panel-view.js",
                    BASE / "src/translator-runtime.js", resources / "local_service.py", GAME / "layout.js",
                    GAME / "adapter.js"], check=True)
    (resources / "translator.bundle.js").write_text("\n;\n".join(bundle), encoding="utf-8")


def icon_png(size: int, output: Path):
    subprocess.run(["/usr/bin/sips", "-Z", str(size), str(ICON), "--out", str(output)],
                   check=True, stdout=subprocess.DEVNULL)


def windows_icon(stage: Path) -> Path:
    sizes = (16, 32, 48, 256)
    directory = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    images = bytearray()
    for size in sizes:
        path = stage / f"icon-{size}.png"
        icon_png(size, path)
        png = path.read_bytes()
        offset = 6 + 16 * len(sizes) + len(images)
        directory.extend(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset))
        images.extend(png)
    (stage / "launcher.ico").write_bytes(directory + images)
    rc = stage / "launcher.rc"
    rc.write_text('1 ICON "launcher.ico"\n', encoding="ascii")
    resource = stage / "launcher-icon.o"
    windres = os.environ.get("WINDOWS_WINDRES", "x86_64-w64-mingw32-windres")
    subprocess.run([windres, rc.name, resource.name], cwd=stage, check=True)
    return resource


def windows(stage: Path, archive: Path):
    product = stage / APP
    resources = product / "resources"
    bundle_assets(resources)
    python = resources / "python"
    with zipfile.ZipFile(archive) as distribution:
        distribution.extractall(python)
    pth = python / "python311._pth"
    pth.write_text(pth.read_text(encoding="utf-8") + "\n..\n", encoding="utf-8")
    cc = os.environ.get("WINDOWS_CC", "x86_64-w64-mingw32-gcc")
    subprocess.run([cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-municode", "-mwindows",
                    "-o", str(product / f"{APP}.exe"), str(ROOT / "launcher" / "windows.c"),
                    str(windows_icon(stage))], check=True)
    shutil.copy2(ROOT / "README.md", product / "README.md")
    return product


def macos(stage: Path, archives: dict[str, Path]):
    product = stage / f"{APP}.app"
    contents = product / "Contents"
    resources = contents / "Resources"
    bundle_assets(resources)
    for architecture, archive in archives.items():
        python = resources / f"python-{architecture}"
        python.mkdir()
        subprocess.run(["/usr/bin/tar", "-xzf", str(archive), "-C", str(python),
                        "--strip-components", "1"], check=True)
    executable = contents / "MacOS" / "launcher"
    executable.parent.mkdir()
    shutil.copy2(ROOT / "launcher" / "macos.sh", executable)
    iconset = stage / "Launcher.iconset"
    iconset.mkdir()
    for size in (16, 32, 128, 256, 512):
        icon_png(size, iconset / f"icon_{size}x{size}.png")
        icon_png(2 * size, iconset / f"icon_{size}x{size}@2x.png")
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", "-o", str(resources / "Launcher.icns"),
                    str(iconset)], check=True)
    (contents / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleExecutable": "launcher", "CFBundleIdentifier": "fun.vnrevival.love-and-corruption-translator",
        "CFBundleName": APP, "CFBundlePackageType": "APPL", "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION, "LSMinimumSystemVersion": "12.0",
        "CFBundleIconFile": "Launcher.icns",
        "NSAppleEventsUsageDescription": "Show the game-file chooser and launcher messages.",
    }))
    shutil.copy2(ROOT / "README.md", stage / "README.md")
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", str(product)], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(product)], check=True)
    return product


def release_source() -> dict:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    commit = git("rev-parse", "HEAD")
    if git("status", "--porcelain") or commit != git("rev-parse", "origin/main"):
        raise ValueError("Package from a clean checkout of the commit pushed to origin/main.")
    return {
        "schemaVersion": 1,
        "gameSlug": GAME.name,
        "version": VERSION,
        "repositoryUrl": git("remote", "get-url", "origin").removesuffix(".git"),
        "sourceCommit": commit,
        "sourceTreeClean": True,
    }


def package(platform: str, archives: dict[str, Path], provenance: dict):
    filename = f"Love-and-Corruption-Translator-{platform}-{VERSION}.zip"
    target = DIST / filename
    with tempfile.TemporaryDirectory(prefix=f"{platform}-", dir=BUILD) as tmp:
        stage = Path(tmp)
        product = (windows(stage, archives["windows"]) if platform == "Windows"
                   else macos(stage, archives))
        candidate = stage / "product.zip"
        if platform == "macOS":
            subprocess.run(["/usr/bin/ditto", "-c", "-k", "--keepParent", "--norsrc",
                            str(product), str(candidate)], check=True)
            with zipfile.ZipFile(candidate, "a", compression=zipfile.ZIP_DEFLATED) as package_zip:
                package_zip.write(stage / "README.md", "README.md")
        else:
            with zipfile.ZipFile(candidate, "w", compression=zipfile.ZIP_DEFLATED) as package_zip:
                for file in sorted(product.rglob("*")):
                    if file.is_file():
                        package_zip.write(file, file.relative_to(stage))
        with zipfile.ZipFile(candidate, "a", compression=zipfile.ZIP_DEFLATED) as package_zip:
            package_zip.writestr("vnrevival-release.json", json.dumps({**provenance, "platform": platform.lower()}) + "\n")
        with zipfile.ZipFile(candidate) as zipped:
            if zipped.testzip() is not None:
                raise ValueError(f"Archive failed integrity verification: {filename}")
        size = candidate.stat().st_size
        if size > 100_000_000:
            raise ValueError(f"{filename} exceeds 100 MB")
        if release_source() != provenance:
            raise ValueError("The checkout changed while building the release package.")
        candidate.replace(target)
    print(f"{sha256(target)}  {filename}  ({size:,} bytes)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("all", "Windows", "macOS"), default="all")
    parser.add_argument("--bundle-only", action="store_true", help="stage the browser bundle and launcher for tests")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    if args.bundle_only:
        bundle_assets(BUILD / "resources")
        return
    provenance = release_source()
    platforms = ("Windows", "macOS") if args.platform == "all" else (args.platform,)
    required = {"Windows": ("windows",), "macOS": ("aarch64", "x86_64")}
    all_runtimes = [key for platform in platforms for key in required[platform]]
    DIST.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=len(all_runtimes)) as pool:
        archives = dict(zip(all_runtimes, pool.map(runtime_archive, all_runtimes)))
        for platform in platforms:
            package(platform, {key: archives[key] for key in required[platform]}, provenance)


if __name__ == "__main__":
    main()
