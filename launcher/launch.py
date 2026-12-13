"""Install and launch the SugarCube game in an isolated Chromium app window."""
from __future__ import annotations

import argparse
import base64
from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
from html.parser import HTMLParser
import http.client
from itertools import count
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlsplit
import webbrowser

from game_download import DownloadError, OFFICIAL_GAME_URL, install_game, installed_entry
from local_service import (
    BridgeError, LocalServiceBridge, LocalServiceHTTPServer, LocalServiceRequestHandler,
    _receive_websocket_message, _send_websocket_frame,
)


APP_NAME = "Love and Corruption Translator"
GAME_ID = "love-and-corruption"
GAME_IFID = "FA801BD9-3F8E-4A97-8D2D-2CF9F6417EF0"
RESOURCES = Path(__file__).resolve().parent
GAME_PAGE = "https://airell.itch.io/love-and-corruption"
START_TIMEOUT = 25
MAX_GAME_BYTES = 96 * 1024 * 1024


class LaunchError(Exception):
    pass


class StoryIdentity(HTMLParser):
    def __init__(self):
        super().__init__()
        self.valid = False
        self.finished = False

    def handle_starttag(self, tag, attrs):
        if tag != "tw-storydata":
            return
        data = dict(attrs)
        self.valid = (
            data.get("name") == "Love and Corruption"
            and data.get("ifid", "").upper() == GAME_IFID
            and data.get("format") == "SugarCube"
        )
        self.finished = True


def validated_game(path: Path) -> Path:
    path = path.expanduser().resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in {".html", ".htm"}:
        raise LaunchError("Select the HTML file from the extracted Love and Corruption download.")
    if path.stat().st_size > MAX_GAME_BYTES:
        raise LaunchError("The selected game file is larger than the supported HTML build.")
    identity = StoryIdentity()
    with path.open(encoding="utf-8-sig", errors="replace") as entry:
        while not identity.finished:
            chunk = entry.read(65536)
            if not chunk:
                break
            identity.feed(chunk)
    if not identity.valid:
        raise LaunchError("The selected file is not the Love and Corruption SugarCube game.")
    return path


def user_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path.home() / "Library" / "Application Support"
    return base / "VN Revival" / APP_NAME


def windows_dialog(script: str, *, env=None) -> str:
    powershell = Path(os.environ.get("SystemRoot", "C:/Windows")) / (
        "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    result = subprocess.run(
        [str(powershell), "-NoProfile", "-STA", "-Command", script],
        capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW, env=env,
    )
    return result.stdout.decode("utf-8").rstrip("\r\n")


def game_setup_action(message: str) -> str:
    if sys.platform == "win32":
        return windows_dialog(r"""
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Love and Corruption setup'
$form.StartPosition = 'CenterScreen'
$form.AutoSize = $true
$form.AutoSizeMode = 'GrowAndShrink'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$content = New-Object System.Windows.Forms.FlowLayoutPanel
$content.AutoSize = $true
$content.FlowDirection = 'TopDown'
$content.WrapContents = $false
$content.Padding = [System.Windows.Forms.Padding]::new(16)
$body = New-Object System.Windows.Forms.Label
$body.AutoSize = $true
$body.MaximumSize = [System.Drawing.Size]::new(420, 0)
$body.Text = $env:LAC_SETUP_MESSAGE
$link = New-Object System.Windows.Forms.LinkLabel
$link.AutoSize = $true
$link.Text = 'Official game page on itch.io'
$link.Add_LinkClicked({ $form.DialogResult = 'Retry' })
$buttons = New-Object System.Windows.Forms.FlowLayoutPanel
$buttons.AutoSize = $true
$browse = New-Object System.Windows.Forms.Button
$browse.AutoSize = $true
$browse.Text = 'Choose file'
$browse.DialogResult = 'OK'
$cancel = New-Object System.Windows.Forms.Button
$cancel.Text = 'Cancel'
$cancel.DialogResult = 'Cancel'
$buttons.Controls.AddRange(@($browse, $cancel))
$content.Controls.AddRange(@($body, $link, $buttons))
$form.Controls.Add($content)
$form.AcceptButton = $browse
$form.CancelButton = $cancel
switch ($form.ShowDialog()) {
    'Retry' { [Console]::Write('page') }
    'OK'    { [Console]::Write('file') }
}
""", env={**os.environ, "LAC_SETUP_MESSAGE": message})
    result = subprocess.run(
        ["/usr/bin/osascript", "-e", "on run argv", "-e", '''
try
    set choice to button returned of (display dialog (item 1 of argv) with title "Love and Corruption setup" ¬
        buttons {"Cancel", "Open itch.io", "Choose file"} default button "Choose file" cancel button "Cancel")
    if choice is "Open itch.io" then return "page"
    return "file"
on error number -128
    return ""
end try
''', "-e", "end run", message],
        capture_output=True, check=True,
    )
    return result.stdout.decode("utf-8").rstrip("\r\n")


def choose_game_file() -> Path | None:
    if sys.platform == "win32":
        selected = windows_dialog(r"""
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Windows.Forms
$dialog = New-Object System.Windows.Forms.OpenFileDialog
$dialog.Title = 'Select the Love and Corruption Public ZIP or extracted HTML'
$dialog.Filter = 'Public ZIP or game HTML (*.zip;*.html;*.htm)|*.zip;*.html;*.htm'
if ($dialog.ShowDialog() -eq 'OK') { [Console]::Write($dialog.FileName) }
""")
    else:
        result = subprocess.run(
            ["/usr/bin/osascript", "-e",
             'try\nPOSIX path of (choose file with prompt "Select the Love and Corruption Public ZIP or extracted HTML")'
             '\non error number -128\nreturn ""\nend try'],
            capture_output=True, check=True,
        )
        selected = result.stdout.decode("utf-8").rstrip("\r\n")
    return Path(selected) if selected else None


def browser_executable() -> Path:
    if sys.platform == "win32":
        roots = [Path(os.environ[key]) for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
                 if os.environ.get(key)]
        candidates = (
            root / relative
            for relative in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe",
                             "Chromium/Application/chrome.exe")
            for root in roots
        )
    else:
        candidates = (
            root / relative
            for relative in ("Google Chrome.app/Contents/MacOS/Google Chrome",
                             "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                             "Chromium.app/Contents/MacOS/Chromium")
            for root in (Path("/Applications"), Path.home() / "Applications")
        )
    browser = next((path for path in candidates if path.is_file()), None)
    if browser is None:
        raise LaunchError("Install Google Chrome or Microsoft Edge to open the game.")
    return browser


@contextmanager
def launcher_lock(data_dir: Path):
    data_dir.mkdir(parents=True, exist_ok=True)
    with (data_dir / "launcher.lock").open("ab+") as lock_file:
        if lock_file.tell() == 0:
            lock_file.write(b"\0")
            lock_file.flush()
        lock_file.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise LaunchError("The translator is already open. Close its game window before launching again.") from error
        yield


def open_game_file(data_dir: Path, candidate: Path) -> Path:
    if candidate.suffix.lower() == ".zip":
        return install_game(data_dir, candidate.expanduser(), validated_game)
    return validated_game(candidate)


def selected_game(data_dir: Path, requested: Path | None, download_url: str = OFFICIAL_GAME_URL) -> Path | None:
    if requested is not None:
        return open_game_file(data_dir, requested)
    stored = data_dir / "game-path.txt"
    reselect = data_dir / ".reselect-game-executable"
    if stored.is_file() and not reselect.exists():
        try:
            return validated_game(Path(stored.read_text(encoding="utf-8")))
        except (OSError, ValueError, LaunchError):
            pass
    if installed_entry(data_dir).is_file():
        return validated_game(installed_entry(data_dir))
    instructions = "Download v0.4.15 Public from the official game page, then choose the ZIP or its extracted HTML file."
    if download_url:
        try:
            return install_game(data_dir, download_url, validated_game)
        except DownloadError as error:
            instructions = f"{error}\n\n{instructions}"
    while (action := game_setup_action(instructions)) == "page":
        open_public_page(GAME_PAGE)
        instructions = "When the download finishes, choose the ZIP or its extracted HTML file."
    candidate = choose_game_file() if action == "file" else None
    return open_game_file(data_dir, candidate) if candidate is not None else None


def remember_game(data_dir: Path, game: Path) -> None:
    pending = data_dir / "game-path.tmp"
    pending.write_text(str(game), encoding="utf-8")
    pending.replace(data_dir / "game-path.txt")
    (data_dir / ".reselect-game-executable").unlink(missing_ok=True)


def page_targets(port: int) -> list:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", "/json/list", headers={"Connection": "close"})
        response = connection.getresponse()
        payload = response.read(1_048_577)
        if response.status != 200 or len(payload) > 1_048_576:
            raise LaunchError("Could not read the game browser target.")
        targets = json.loads(payload)
    finally:
        connection.close()
    if not isinstance(targets, list):
        raise LaunchError("The game browser returned an invalid target list.")
    return targets


def matching_target(targets: list, game_url: str) -> dict | None:
    expected = unquote(urlsplit(game_url).path)
    for target in targets:
        if not isinstance(target, dict) or target.get("type") != "page":
            continue
        location = urlsplit(str(target.get("url", "")))
        if (location.scheme == "file" and not location.netloc and not location.query
                and unquote(location.path) == expected):
            return target
    return None


def wait_for_target(browser: subprocess.Popen, port_file: Path, game_url: str) -> tuple[int, dict]:
    deadline = time.monotonic() + START_TIMEOUT
    while browser.poll() is None and time.monotonic() < deadline:
        try:
            port = int(port_file.read_text(encoding="ascii").splitlines()[0])
            target = matching_target(page_targets(port), game_url) if 0 < port < 65536 else None
            if target is not None:
                return port, target
        except (OSError, ValueError, IndexError, http.client.HTTPException):
            pass
        time.sleep(0.15)
    raise LaunchError("The browser did not open the game for translation. Close the translator and try again.")


@contextmanager
def devtools_connection(port: int, target: dict):
    url = urlsplit(str(target.get("webSocketDebuggerUrl", "")))
    if (url.scheme != "ws" or url.netloc != f"127.0.0.1:{port}" or url.query or url.fragment
            or not url.path.startswith("/devtools/page/")
            or url.path.rsplit("/", 1)[-1] != target.get("id")
            or not url.path.rsplit("/", 1)[-1].isalnum()):
        raise LaunchError("The browser did not supply a valid game connection.")
    key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    accept = base64.b64encode(hashlib.sha1(
        (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")
    ).digest())
    with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
        request = (
            f"GET {url.path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
            f"Connection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\n"
            f"Sec-WebSocket-Key: {key}\r\n\r\n"
        )
        connection.sendall(request.encode("ascii"))
        header = bytearray()
        while not header.endswith(b"\r\n\r\n") and len(header) < 16384:
            byte = connection.recv(1)
            if not byte:
                break
            header.extend(byte)
        lines = bytes(header).split(b"\r\n")
        headers = {name.strip().lower(): value.strip() for name, _, value in
                   (line.partition(b":") for line in lines[1:] if b":" in line)}
        if (not header.endswith(b"\r\n\r\n") or not lines[0].startswith(b"HTTP/1.1 101 ")
                or not secrets.compare_digest(headers.get(b"sec-websocket-accept", b""), accept)):
            raise LaunchError("The browser rejected the game connection.")
        yield connection


def devtools_command(connection: socket.socket, request_id: int, method: str, params: dict):
    command = json.dumps({"id": request_id, "method": method, "params": params}).encode("utf-8")
    _send_websocket_frame(connection, 1, command)
    while True:
        reply = json.loads(_receive_websocket_message(connection))
        if reply.get("id") == request_id:
            break
    result = reply.get("result", {})
    if "error" in reply or "exceptionDetails" in result:
        raise LaunchError("The browser could not attach the translation panel.")
    return result


class LauncherBridge(LocalServiceBridge):
    def open_vnrevival_game_page(self, game_slug):
        if game_slug != GAME_ID:
            raise BridgeError("invalid_game", "Unknown game", 400)
        open_public_page(GAME_PAGE)
        return {"ok": True}

    def _translate(self, target, target_name, text, model, preset, base_url,
                   system_prompt=None, model_parameters=None):
        if isinstance(model, str) and "astra" in model.casefold():
            raise BridgeError("openai_model_unavailable", "Choose an allowed translation model.", 400)
        return super()._translate(target, target_name, text, model, preset, base_url,
                                  system_prompt, model_parameters)


def open_public_page(url: str) -> None:
    if sys.platform == "win32":
        os.startfile(url)
    elif sys.platform == "darwin":
        subprocess.run(["/usr/bin/open", url], check=True)
    else:
        webbrowser.open(url)


@contextmanager
def helper(data_dir: Path, token: str, cdp_port: int, game_url: str):
    bridge = LauncherBridge(data_dir, credential_id=GAME_ID, cdp_port=cdp_port,
                            target_url_hint=game_url)
    with LocalServiceHTTPServer(("127.0.0.1", 0), LocalServiceRequestHandler, bridge, token) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def injected_script(game_url: str, helper_port: int, token: str, bundle: str, language: str | None = None) -> str:
    bridge = json.dumps({"baseURL": f"http://127.0.0.1:{helper_port}", "token": token, "language": language})
    return (
        "(() => {\n"
        f"const expectedPath = new URL({json.dumps(game_url)}).pathname;\n"
        "if (window !== window.top || location.protocol !== 'file:' || location.host || location.search\n"
        "    || decodeURIComponent(location.pathname) !== decodeURIComponent(expectedPath)) return false;\n"
        "const attach = () => {\n"
        f"window.__vnRevivalLocalBridge = Object.freeze({bridge});\n"
        f"try {{\n{bundle}\n}} finally {{ delete window.__vnRevivalLocalBridge; }}\n"
        "};\n"
        "if (document.body) attach();\n"
        "else document.addEventListener('DOMContentLoaded', attach, {once: true});\n"
        "return true;\n"
        "})();"
    )


def dismiss_extra_blank_windows(connection: socket.socket, request_ids: Iterator[int], targets: list, game_id: str):
    pages = [
        target for target in targets
        if isinstance(target, dict) and target.get("type") == "page" and isinstance(target.get("id"), str)
    ]
    blank_ids = {
        target["id"] for target in pages
        if target["id"] != game_id
        and target.get("url") == "chrome://newtab/" and not target.get("openerId")
    }
    if not blank_ids:
        return

    # Work only in the launcher's private browser. A blank tab inside another
    # window is harmless, and any window with real content should stay open.
    windows = {}
    for page in pages:
        target_id = page["id"]
        info = devtools_command(connection, next(request_ids), "Browser.getWindowForTarget", {"targetId": target_id})
        windows.setdefault(info["windowId"], []).append(target_id)
    for tabs in windows.values():
        if len(tabs) == 1 and tabs[0] in blank_ids:
            target_id = tabs[0]
            info = devtools_command(connection, next(request_ids), "Target.getTargetInfo", {"targetId": target_id})
            target = info["targetInfo"]
            if target.get("url") == "chrome://newtab/" and not target.get("openerId"):
                devtools_command(connection, next(request_ids), "Target.closeTarget", {"targetId": target_id})


def wait_for_close(browser: subprocess.Popen, port: int, target_id: str, connection: socket.socket | None = None):
    request_ids = count(4)
    while browser.poll() is None:
        try:
            targets = page_targets(port)
        except (OSError, ValueError, http.client.HTTPException):
            browser.wait(timeout=8)
            return
        if not any(isinstance(page, dict) and page.get("id") == target_id for page in targets):
            return
        if connection is not None:
            try:
                dismiss_extra_blank_windows(connection, request_ids, targets, target_id)
            except (BridgeError, LaunchError, OSError, ValueError):
                # A window can close itself while the browser is reporting its targets.
                pass
        time.sleep(0.4)


def stop_browser(browser: subprocess.Popen):
    if browser.poll() is None:
        try:
            browser.wait(timeout=3)
        except subprocess.TimeoutExpired:
            browser.terminate()
            try:
                browser.wait(timeout=5)
            except subprocess.TimeoutExpired:
                browser.kill()
                browser.wait()


def launch(game: Path, data_dir: Path, language: str | None = None):
    browser_path = browser_executable()
    profile = data_dir / "browser"
    profile.mkdir(exist_ok=True)
    port_file = profile / "DevToolsActivePort"
    port_file.unlink(missing_ok=True)
    game_url = game.as_uri()
    bundle = (RESOURCES / "translator.bundle.js").read_text(encoding="utf-8")
    browser = subprocess.Popen([
        str(browser_path), f"--user-data-dir={profile}", "--remote-debugging-address=127.0.0.1",
        "--remote-debugging-port=0", "--no-first-run", "--disable-sync", "--disable-extensions",
        "--disable-background-mode", f"--app={game_url}",
    ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port, target = wait_for_target(browser, port_file, game_url)
        token = secrets.token_hex(32)
        with helper(data_dir, token, port, game_url) as helper_port:
            source = injected_script(game_url, helper_port, token, bundle, language)
            with devtools_connection(port, target) as connection:
                devtools_command(connection, 1, "Page.enable", {})
                devtools_command(connection, 2, "Page.addScriptToEvaluateOnNewDocument", {"source": source})
                evaluation = devtools_command(connection, 3, "Runtime.evaluate", {
                    "expression": source, "returnByValue": True,
                })
                if evaluation.get("result", {}).get("value") is not True:
                    raise LaunchError("The browser left the selected game before the panel could attach.")
                remember_game(data_dir, game)
                wait_for_close(browser, port, target["id"], connection)
    finally:
        stop_browser(browser)


def show_error(message: str):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)
    else:
        subprocess.run([
            "/usr/bin/osascript", "-e", "on run argv",
            "-e", 'display alert "Love and Corruption Translator" message (item 1 of argv) as critical',
            "-e", "end run", message,
        ], check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--game", type=Path, help="path to the official Public ZIP or the extracted game HTML")
    parser.add_argument("--game-url", help="direct HTTPS URL for the verified v0.4.15 Public ZIP")
    parser.add_argument("--language", help="initial target language on a new browser profile")
    args = parser.parse_args()
    try:
        data_dir = user_data_dir()
        with launcher_lock(data_dir):
            game = selected_game(data_dir, args.game, args.game_url or OFFICIAL_GAME_URL)
            if game is not None:
                launch(game, data_dir, args.language)
    except (DownloadError, LaunchError) as error:
        show_error(str(error))
        return 1
    except (OSError, ValueError, BridgeError, subprocess.SubprocessError, http.client.HTTPException):
        show_error("Could not start the game. Confirm that the HTML and its assets are extracted and the browser is available.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
