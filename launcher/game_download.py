"""Install the pinned public game archive in the launcher's data directory."""
from __future__ import annotations

import hashlib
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
ARCHIVE_SIZE = 587_534_629
ARCHIVE_SHA256 = "19e8b03e3f7fd07c64e93676129319e7d3b82b8c3f55be7cfd74e5c97ee2b823"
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


def download_archive(url: str, destination: Path) -> None:
    request = Request(https_url(url), headers={"User-Agent": "LoveAndCorruptionTranslator"})
    digest = hashlib.sha256()
    size = 0
    opener = build_opener(HTTPSRedirectHandler())
    try:
        with opener.open(request, timeout=30) as response, destination.open("xb") as output:
            while block := response.read(BLOCK_SIZE):
                size += len(block)
                if size > ARCHIVE_SIZE:
                    raise DownloadError("The game download exceeded its expected size.")
                digest.update(block)
                output.write(block)
    except (URLError, TimeoutError) as error:
        raise DownloadError("Could not download Love and Corruption from the game server.") from error
    if size != ARCHIVE_SIZE or digest.hexdigest() != ARCHIVE_SHA256:
        raise DownloadError("The download does not match the verified v0.4.15 Public archive.")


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


def install_game(data_dir: Path, url: str, validate) -> Path:
    entry = installed_entry(data_dir)
    if entry.parent.exists():
        return validate(entry)
    entry.parent.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=".install-", dir=entry.parent.parent) as directory:
            staging = Path(directory)
            archive = staging / "game.zip"
            download_archive(url, archive)
            extract_archive(archive, staging)
            validate(staging / ARCHIVE_ROOT / GAME_FILE)
            (staging / ARCHIVE_ROOT).rename(entry.parent)
    except (BadZipFile, OSError) as error:
        raise DownloadError("Could not install the game. Check the download connection and available disk space.") from error
    return validate(entry)
