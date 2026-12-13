"""Install Airell's pinned public game archive in the launcher's data directory."""
from __future__ import annotations

import hashlib
from http.client import HTTPException
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile


ARCHIVE_ROOT = "LoveAndCorruption - v0.4.15 Public"
GAME_FILE = "LoveAndCorruption.html"
OFFICIAL_GAME_URL = (
    "https://drive.usercontent.google.com/download"
    "?id=15TZaCK-7lC--cD3YygqXXuP387EIisGZ&export=download&confirm=t&authuser=0"
)
ARCHIVE_SIZE = 587_551_253
ARCHIVE_SHA256 = "9d72dd794fb1b4bbb406aa2aaedee0ef035b137fcc7b7cff79fceb90a8352bed"
BLOCK_SIZE = 1024 * 1024


class DownloadError(Exception):
    pass


def https_url(value: str) -> str:
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.password is not None or url.fragment):
        raise DownloadError("The game download needs a direct HTTPS URL.")
    return value


class HTTPSRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def copy_verified_archive(source, destination: Path) -> None:
    digest = hashlib.sha256()
    size = 0
    with destination.open("xb") as output:
        while block := source.read(BLOCK_SIZE):
            size += len(block)
            if size > ARCHIVE_SIZE:
                raise DownloadError("The game archive exceeded its expected size.")
            digest.update(block)
            output.write(block)
    if size != ARCHIVE_SIZE or digest.hexdigest() != ARCHIVE_SHA256:
        raise DownloadError("The file does not match Airell's v0.4.15 Public archive on itch.io.")


def download_archive(url: str, destination: Path) -> None:
    request = Request(https_url(url), headers={"User-Agent": "LoveAndCorruptionTranslator"})
    opener = build_opener(HTTPSRedirectHandler())
    try:
        with opener.open(request, timeout=30) as response:
            copy_verified_archive(response, destination)
    except (URLError, TimeoutError, HTTPException) as error:
        raise DownloadError("Could not download Love and Corruption from Airell's public download link.") from error


def extract_archive(archive: Path, staging: Path) -> None:
    with ZipFile(archive) as package:
        members = package.infolist()
        if len(members) > 2500 or sum(item.file_size for item in members) > 700_000_000:
            raise DownloadError("The game archive expands beyond the expected limits.")
        seen = set()
        for item in members:
            name = item.orig_filename
            parts = name.rstrip("/").split("/")
            mode = stat.S_IFMT(item.external_attr >> 16)
            if (parts[0] != ARCHIVE_ROOT or any(
                    part in {"", ".", ".."} or part.endswith((" ", ".")) or
                    any(char in part for char in '\\\x00:<>|"?*')
                    for part in parts
                ) or mode not in {0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG}):
                raise DownloadError("The game archive contains an invalid file path.")
            path = PurePosixPath(*parts)
            key = str(path).casefold()
            if key in seen:
                raise DownloadError("The game archive contains duplicate file paths.")
            seen.add(key)
            target = staging.joinpath(*parts)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with package.open(item) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output, BLOCK_SIZE)


def installed_entry(data_dir: Path) -> Path:
    return data_dir / "games" / ARCHIVE_ROOT / GAME_FILE


def install_game(data_dir: Path, source: str | Path, validate) -> Path:
    entry = installed_entry(data_dir)
    if entry.parent.exists():
        return validate(entry)
    entry.parent.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=".install-", dir=entry.parent.parent) as directory:
            staging = Path(directory)
            archive = staging / "game.zip"
            if isinstance(source, Path):
                with source.open("rb") as local_archive:
                    copy_verified_archive(local_archive, archive)
            else:
                download_archive(source, archive)
            extract_archive(archive, staging)
            validate(staging / ARCHIVE_ROOT / GAME_FILE)
            (staging / ARCHIVE_ROOT).rename(entry.parent)
    except (BadZipFile, OSError) as error:
        raise DownloadError("Could not install the game. Check that the archive is readable and that there is enough disk space.") from error
    return validate(entry)
