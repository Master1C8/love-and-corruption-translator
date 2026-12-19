from __future__ import annotations

import hashlib
import http.client
import io
from itertools import count
import json
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import URLError
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / ".build" / "resources"
sys.path.insert(0, str(RESOURCES))

import launch
import game_download
from local_service import BridgeError, LocalServiceBridge


FIXTURE = """<!doctype html><html><head><meta charset="utf-8">
<title>Love and Corruption v0.4.15</title></head><body>
<tw-storydata name="Love and Corruption" format="SugarCube"
 ifid="FA801BD9-3F8E-4A97-8D2D-2CF9F6417EF0" hidden>Unrendered prose</tw-storydata>
<div id="passages"><div class="passage"><p id="line">The road is quiet.</p>
</div></div>
<div class="actionLink" id="next">Continue</div>
<div id="skillTooltip" hidden>Skill description</div>
<div id="saves-list"><div>My private save name</div></div>
<script>
const realFetch = window.fetch.bind(window);
let requests = [];
window.fetch = (input, init) => {
    const url = new URL(input);
    if (url.hostname === "127.0.0.1") return realFetch(input, init);
    if (url.hostname !== "translate.googleapis.com") return Promise.reject("unexpected provider");
    const text = url.searchParams.get("q");
    const lang = url.searchParams.get("tl");
    requests.push({text, lang});
    const names = { "zh-CN": ["西", "北", "东", "南"],
                    ar: ["غرب", "شمال", "شرق", "جنوب"] }[lang];
    const arrow = Array.from(text)[0];
    const direction = ["🡸", "🡹", "🡺", "🡻"].indexOf(arrow);
    let result = text.includes("A VRTM") ? "Rewritten marker" : lang + ": " + text;
    if (names && direction >= 0) result = arrow + " " + names[direction];
    const response = new Response(JSON.stringify([[[result]]]));
    if (window.holdTranslation) return new Promise(resolve => window.completePending = () => resolve(response));
    return Promise.resolve(response);
};
document.querySelector("#next").onclick = (event) => {
    event.preventDefault();
    const replacement = document.createElement("p");
    replacement.id = "line";
    replacement.textContent = "A new scene appears.";
    document.querySelector("#line").replaceWith(replacement);
};
</script></body></html>"""


class LauncherChecks(unittest.TestCase):
    def test_download_verifies_archive_before_installing_and_reuses_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            archive = io.BytesIO()
            with ZipFile(archive, "w") as package:
                package.writestr(f"{game_download.ARCHIVE_ROOT}/{game_download.GAME_FILE}", FIXTURE)
                package.writestr(f"{game_download.ARCHIVE_ROOT}/assets/icon.txt", "Game asset")
            content = archive.getvalue()
            with patch.object(game_download, "ARCHIVE_SIZE", len(content)), patch.object(
                game_download, "build_opener"
            ) as opener:
                opener.return_value.open.side_effect = lambda *args, **kwargs: io.BytesIO(content)
                with self.assertRaisesRegex(game_download.DownloadError, "does not match"):
                    game_download.install_game(data, game_download.OFFICIAL_GAME_URL, launch.validated_game)
                self.assertFalse(game_download.installed_entry(data).parent.exists())
                with patch.object(game_download, "ARCHIVE_SHA256", hashlib.sha256(content).hexdigest()):
                    entry = launch.selected_game(data, None)
                    self.assertEqual(entry, game_download.installed_entry(data).resolve())
                    self.assertEqual((entry.parent / "assets/icon.txt").read_text(), "Game asset")
                    self.assertEqual(launch.selected_game(data, None), entry)
                    self.assertEqual(opener.return_value.open.call_count, 2)
                    request = opener.return_value.open.call_args.args[0]
                    self.assertEqual(request.full_url, game_download.OFFICIAL_GAME_URL)
                    self.assertEqual(request.host, "drive.usercontent.google.com")
                self.assertEqual(list((data / "games").glob(".install-*")), [])

    def test_falls_back_to_verified_local_zip_when_the_official_download_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            archive = data / "Official ZIP.zip"
            with ZipFile(archive, "w") as package:
                package.writestr(f"{game_download.ARCHIVE_ROOT}/{game_download.GAME_FILE}", FIXTURE)
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            with patch.object(game_download, "ARCHIVE_SIZE", archive.stat().st_size), patch.object(
                game_download, "ARCHIVE_SHA256", digest
            ), patch.object(game_download, "build_opener") as opener, patch.object(
                launch, "game_setup_action", side_effect=["page", "file"]
            ) as setup, patch.object(launch, "open_public_page") as browser, patch.object(
                launch, "choose_game_file", return_value=archive
            ):
                opener.return_value.open.side_effect = URLError("temporary failure")
                entry = launch.selected_game(data, None)
            self.assertEqual(entry, game_download.installed_entry(data).resolve())
            self.assertEqual(entry.read_text(encoding="utf-8"), FIXTURE)
            browser.assert_called_once_with(launch.GAME_PAGE)
            self.assertIn("Could not download", setup.call_args_list[0].args[0])
            self.assertIn("When the download finishes", setup.call_args_list[1].args[0])
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), digest)

    def test_cancelling_manual_setup_keeps_the_browser_closed(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            launch, "game_setup_action", return_value=""
        ), patch.object(launch, "open_public_page") as browser, patch.object(launch, "choose_game_file") as picker:
            self.assertIsNone(launch.selected_game(Path(tmp), None, download_url=""))
        browser.assert_not_called()
        picker.assert_not_called()

    def test_archive_rejects_paths_outside_the_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            archive = folder / "game.zip"
            with ZipFile(archive, "w") as package:
                package.writestr(f"{game_download.ARCHIVE_ROOT}/../outside", "invalid")
            with self.assertRaisesRegex(game_download.DownloadError, "invalid file path"):
                game_download.extract_archive(archive, folder / "staging")
            self.assertFalse((folder / "outside").exists())

    def test_game_identity_and_unmodified_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "Game file.html"
            page.write_text(FIXTURE, encoding="utf-8")
            expected = page.read_bytes()
            self.assertEqual(launch.validated_game(page), page.resolve())
            self.assertEqual(page.read_bytes(), expected)
            page.write_text(FIXTURE.replace(launch.GAME_IFID, "another-ifid"), encoding="utf-8")
            with self.assertRaisesRegex(launch.LaunchError, "SugarCube game"):
                launch.validated_game(page)

    def test_cdp_selects_the_exact_file(self):
        url = "file:///tmp/Love%20and%20Corruption/index.html"
        other_target = {"type": "page", "url": url.replace("/tmp/", "/other/"), "id": "OTHER"}
        target = {"type": "page", "url": url + "#passage", "id": "GAME"}
        self.assertIs(launch.matching_target([other_target, target], url), target)
        self.assertIsNone(launch.matching_target([other_target], url))

    def test_dismisses_only_a_standalone_blank_chrome_window(self):
        pages = [
            {"type": "page", "id": name, "url": url}
            for name, url in [
                ("game", "file:///game.html"),
                ("extra", "chrome://newtab/"),
                ("tab", "chrome://newtab/"),
                ("site", "https://example.test/"),
                ("navigating", "chrome://newtab/"),
                ("opened-by-game", "chrome://newtab/"),
            ]
        ]
        pages[-1]["openerId"] = "game"
        windows = {"game": 1, "extra": 2, "tab": 3, "site": 3, "navigating": 4, "opened-by-game": 5}
        closed = []

        def command(connection, request_id, method, params):
            target = params["targetId"]
            if method == "Browser.getWindowForTarget":
                return {"windowId": windows[target]}
            if method == "Target.getTargetInfo":
                url = "https://example.test/" if target == "navigating" else "chrome://newtab/"
                return {"targetInfo": {"url": url}}
            self.assertEqual(method, "Target.closeTarget")
            closed.append(target)
            return {"success": True}

        with patch.object(launch, "devtools_command", side_effect=command):
            launch.dismiss_extra_blank_windows(None, count(), pages, "game")
        self.assertEqual(closed, ["extra"])

    def test_help_opens_the_guide_and_rejects_other_games(self):
        with tempfile.TemporaryDirectory() as data, patch.object(launch, "open_public_page") as external, \
                patch.object(LocalServiceBridge, "_open_external_url") as browser:
            bridge = launch.LauncherBridge(Path(data), credential_id=launch.GAME_ID)
            with self.assertRaises(BridgeError):
                bridge.open_vnrevival_game_page("other")
            bridge.open_vnrevival_game_page(launch.GAME_ID)
            browser.assert_called_once_with("https://vnrevival.fun/ru/games/love-and-corruption#translation-how-title")
            external.assert_not_called()

    def test_astra_rejected_before_provider_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = launch.LauncherBridge(Path(tmp))
            args = ["es", "Spanish", "A test.", "openai/GPT-6.2-ASTRA", "custom", "", None, None]
            with patch.object(LocalServiceBridge, "_translate", return_value={"translatedText": "ok"}) as upstream:
                with self.assertRaises(BridgeError) as caught:
                    bridge._translate(*args)
                self.assertEqual(caught.exception.code, "openai_model_unavailable")
                upstream.assert_not_called()
                args[3] = "gpt-6.2-sol"
                self.assertEqual(bridge._translate(*args), {"translatedText": "ok"})
                upstream.assert_called_once_with(*args)

    def test_browser_attachment_provider_stub_reload_and_helper_shutdown(self):
        try:
            browser_path = launch.browser_executable()
        except launch.LaunchError as error:
            self.skipTest(str(error))
        glossary_ready = threading.Event()
        glossary_requested = threading.Event()

        def glossary_response(request, **kwargs):
            url = request.full_url
            self.assertIn("/games/love-and-corruption/glossary?", url)
            glossary_requested.set()
            self.assertTrue(glossary_ready.wait(12))
            payload = {"total": 4, "entries": [
                {"id": "1", "term": "road", "translation": {"term": "дорога"}},
                {"id": "2", "term": "new scene", "translation": {"term": "новая сцена"}},
                {"id": "3", "term": "Kristan", "translation": {"term": "Кристан"}},
                {"id": "4", "term": "Silversword", "translation": {"term": "Серебряный Меч"}},
            ]}
            response = io.BytesIO(json.dumps(payload).encode())
            response.geturl = lambda: url
            return response

        with tempfile.TemporaryDirectory(prefix="lac-launcher-test-") as tmp, patch(
            "local_service.open_url", side_effect=glossary_response
        ):
            folder = Path(tmp)
            game = folder / "Synthetic game.html"
            game.write_text(FIXTURE, encoding="utf-8")
            game_url = game.resolve().as_uri()
            profile = folder / "profile"
            browser = subprocess.Popen([
                str(browser_path), "--headless", "--disable-background-networking",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                f"--user-data-dir={profile}", "--remote-debugging-address=127.0.0.1",
                "--remote-debugging-port=0", "--no-first-run", "--disable-background-mode",
                f"--app={game_url}",
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                port, target = launch.wait_for_target(browser, profile / "DevToolsActivePort", game_url)
                token = secrets.token_hex(32)
                with launch.helper(folder / "helper", token, port, game_url) as helper_port:
                    bundle = (RESOURCES / "translator.bundle.js").read_text(encoding="utf-8")
                    source = launch.injected_script(game_url, helper_port, token, bundle, "ru")
                    with launch.devtools_connection(port, target) as connection:
                        sequence = count(1)

                        def command(method, **params):
                            return launch.devtools_command(connection, next(sequence), method, params)

                        def evaluate(expression):
                            return command("Runtime.evaluate", expression=expression, returnByValue=True,
                                           awaitPromise=True).get("result", {}).get("value")

                        def wait_until(expression):
                            deadline = time.monotonic() + 8
                            while time.monotonic() < deadline:
                                try:
                                    if evaluate(expression):
                                        return
                                except launch.LaunchError:
                                    pass
                                time.sleep(0.15)
                            self.fail(f"Browser condition failed: {expression}")

                        command("Page.enable")
                        command("Page.addScriptToEvaluateOnNewDocument", source=(
                            "window.fixtureInjectionStarted = true; "
                            "window.addEventListener('error', e => window.fixtureInjectionError = e.message);\n" + source
                        ))
                        self.assertIs(evaluate(source), True)
                        wait_until("window.__vnRevivalTranslator?.gameId === 'love-and-corruption'")
                        self.assertEqual(evaluate("""
                            VNRevivalGameAdapter.classifyNode(document.querySelector('#next').firstChild)
                        """), "control")
                        self.assertEqual(evaluate("""
                            VNRevivalGameAdapter.classifyNode(document.querySelector('#skillTooltip').firstChild)
                        """), "tooltip")
                        evaluate(source)
                        self.assertEqual(evaluate(
                            "document.querySelectorAll('#vnrevival-translator-love-and-corruption').length"), 1)
                        self.assertTrue(evaluate("!window.__vnRevivalLocalBridge"))
                        self.assertEqual(evaluate(
                            f"fetch('http://127.0.0.1:{helper_port}/v1/health').then(r => r.status)"), 401)
                        headers = json.dumps({"X-VNRevival-Token": token})
                        self.assertEqual(evaluate(
                            f"fetch('http://127.0.0.1:{helper_port}/v1/health', "
                            f"{{headers:{headers}}}).then(r => r.status)"), 200)
                        self.assertTrue(glossary_requested.wait(8))
                        self.assertEqual(evaluate("requests.length"), 0)
                        self.assertEqual(evaluate("document.querySelector('#line').textContent"), "The road is quiet.")
                        glossary_ready.set()
                        wait_until("document.querySelector('#line').textContent === 'ru: The дорога is quiet.'")
                        wait_until("document.querySelector('#next').textContent === 'ru: Continue'")
                        self.assertFalse(evaluate("requests.some(r => r.text.includes('private save'))"))
                        evaluate("document.querySelector('#next').click()")
                        wait_until("document.querySelector('#line').textContent === 'ru: A новая сцена ru: appears.'")
                        evaluate("window.__vnRevivalTranslator.showOriginal()")
                        self.assertEqual(evaluate("document.querySelector('#line').textContent"), "A new scene appears.")
                        self.assertEqual(evaluate("window.__vnRevivalTranslator.settings().language"), "ru")
                        command("Page.reload")
                        try:
                            wait_until("window.__vnRevivalTranslator?.settings().language === 'ru'")
                        except AssertionError:
                            self.fail(str(evaluate("({url: location.href, started: window.fixtureInjectionStarted, "
                                "error: window.fixtureInjectionError, "
                                "loaded: !!window.__vnRevivalTranslator, "
                                "language: window.__vnRevivalTranslator?.settings().language, "
                                "readyState: document.readyState})")))
                        wait_until("document.querySelector('#line').textContent === 'ru: The дорога is quiet.'")
                        self.assertEqual(evaluate("requests.length"), 0)
                        evaluate("""
                            (() => {
                                window.holdTranslation = true;
                                const panel = document.querySelector('#vnrevival-translator-love-and-corruption');
                                window.selectLanguage = value => {
                                    const select = panel.shadowRoot.querySelector('.language');
                                    select.value = value;
                                    select.dispatchEvent(new Event('change'));
                                };
                                window.__vnRevivalTranslator.showTranslations();
                                document.querySelector('#line').textContent = 'Waiting for a reply.';
                                window.selectLanguage('es');
                            })()
                        """)
                        wait_until("typeof window.completePending === 'function'")
                        evaluate("window.selectLanguage('en'); window.completePending();")
                        wait_until("window.__vnRevivalTranslator.settings().language === 'en'")
                        time.sleep(0.4)
                        self.assertEqual(evaluate("document.querySelector('#line').textContent"), "Waiting for a reply.")

                        self.check_game_layout(command, evaluate, wait_until)
                        self.check_main_menu(evaluate, wait_until)
                        self.check_character_name(evaluate, wait_until)
                        self.check_per_language_font_sizes(command, evaluate, wait_until)

                    cdp = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                    try:
                        cdp.request("GET", "/json/close/" + target["id"])
                        self.assertEqual(cdp.getresponse().status, 200)
                    finally:
                        cdp.close()
                    launch.wait_for_close(browser, port, target["id"])

                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", helper_port), timeout=1)
            finally:
                launch.stop_browser(browser)

    def check_game_layout(self, command, evaluate, wait_until):
        command("Page.reload")
        wait_until("window.__vnRevivalTranslator && document.querySelector('#line')?.textContent === 'The road is quiet.'")
        evaluate((ROOT / "tests" / "layout_fixture.js").read_text(encoding="utf-8"))
        command("Emulation.setDeviceMetricsOverride", width=1440, height=980,
                deviceScaleFactor=1, mobile=False)
        wait_until("parseFloat(document.documentElement.style.getPropertyValue('--lac-action-menu-height')) > 0")
        evaluate("layoutFixture.setStyleEnabled(false)")
        original = evaluate("layoutFixture.inspect()")
        for check in ("clearsMenu", "portraitClear", "dialogueFits", "shortcutFits"):
            self.assertFalse(original[check], f"The fixture did not reproduce {check} without the layout fix")
        evaluate("""
            (() => {
                const panel = document.querySelector('#vnrevival-translator-love-and-corruption');
                const language = panel.shadowRoot.querySelector('.language');
                language.value = 'ru';
                language.dispatchEvent(new Event('change'));
                window.__vnRevivalTranslator.showTranslations();
            })()
        """)
        wait_until("document.querySelector('#button-2').dataset.vnrevivalLanguage === 'ru'")
        self.assertFalse(evaluate("layoutFixture.inspect().cellBordersClear"),
                         "A translated button must reproduce the original grid overlap in this fixture")
        evaluate("layoutFixture.setStyleEnabled(true)")

        for width, height in ((1440, 980), (960, 640), (720, 560)):
            with self.subTest(viewport=(width, height)):
                command("Emulation.setDeviceMetricsOverride", width=width, height=height,
                        deviceScaleFactor=1, mobile=False)
                wait_until("layoutFixture.inspect().clearsMenu")
                self.assertTrue(evaluate("Object.values(layoutFixture.inspect()).every(Boolean)"),
                                evaluate("[layoutFixture.inspect(), layoutFixture.shortcutGeometry()]"))
                self.assertTrue(evaluate("layoutFixture.lastLineReachable()"))
        pointer = evaluate("layoutFixture.shortcutHoverPoint()")
        command("Input.dispatchMouseEvent", type="mouseMoved", **pointer)
        wait_until("document.querySelector('#button-2').matches(':hover')")
        self.assertIn("inset", evaluate("getComputedStyle(document.querySelector('#button-2')).boxShadow"))
        self.assertEqual(evaluate("""
            (() => {
                const { x, y } = layoutFixture.shortcutHoverPoint();
                return document.elementFromPoint(x, y).closest('.actionLink').id;
            })()
        """), "button-2")

        self.check_direction_arrow_fonts(command, evaluate, wait_until)
        evaluate("layoutFixture.replaceMenu(true)")
        wait_until("document.documentElement.style.getPropertyValue('--lac-action-menu-height') === '0px'")
        evaluate("layoutFixture.replaceMenu(false)")
        wait_until("parseFloat(document.documentElement.style.getPropertyValue('--lac-action-menu-height')) > 0")
        self.assertLess(evaluate("layoutFixture.showBattle('BattleIntro')"), 720)
        self.assertTrue(evaluate("layoutFixture.inspect().clearsHud && layoutFixture.inspect().clearsMenu"))
        self.assertEqual(evaluate("layoutFixture.showBattle('BattlePlayerOptions')"), 720)

    def check_direction_arrow_fonts(self, command, evaluate, wait_until):
        command("DOM.enable")
        command("CSS.enable")
        document = command("DOM.getDocument")["root"]["nodeId"]
        evaluate("""
            window.selectDirectionLanguage = locale => {
                const language = document.querySelector('#vnrevival-translator-love-and-corruption')
                    .shadowRoot.querySelector('.language');
                language.value = locale;
                language.dispatchEvent(new Event('change'));
            };
        """)
        for locale, labels in (
            ("en", ["🡸 West", "🡹 North", "🡺 East", "🡻 South"]),
            ("zh", ["🡸 西", "🡹 北", "🡺 东", "🡻 南"]),
            ("ar", ["🡸 غرب", "🡹 شمال", "🡺 شرق", "🡻 جنوب"]),
        ):
            with self.subTest(direction_language=locale):
                evaluate(f"selectDirectionLanguage({json.dumps(locale)})")
                expected = json.dumps(labels)
                wait_until(f"""{expected}.every((label, index) =>
                    document.getElementById('button-' + (index + 2)).firstChild.nodeValue === label)
                """)
                evaluate("document.fonts.ready.then(() => true)")
                for index in range(2, 6):
                    node = command("DOM.querySelector", nodeId=document, selector=f"#button-{index}")["nodeId"]
                    fonts = command("CSS.getPlatformFontsForNode", nodeId=node)["fonts"]
                    self.assertEqual(
                        [(font["familyName"], font["glyphCount"]) for font in fonts if font["isCustomFont"]],
                        [("LAC Navigation Arrows", 1)],
                    )
                    self.assertTrue(any(not font["isCustomFont"] and font["glyphCount"] for font in fonts))
        evaluate("selectDirectionLanguage('ru')")
        wait_until("document.querySelector('#button-2').dataset.vnrevivalLanguage === 'ru'")

    def check_main_menu(self, evaluate, wait_until):
        evaluate("""
            document.querySelector('#passages').className = 'menuPassageProp-MainMenu';
            document.body.insertAdjacentHTML('beforeend',
                '<div id="menu-dialog"><button>Confirm menu choice</button></div>');
            window.openMenuFixture = passage => {
                document.body.dataset.tags = 'map:MainMenu noSave nobr';
                document.querySelector('#passages').innerHTML =
                    `<div class="passage" data-passage="${passage}" data-tags="map:MainMenu noSave nobr">
                        <button>Open ${passage} screen</button></div>`;
            };
            openMenuFixture('Start');
        """)
        self.assertEqual(evaluate("""
            (() => {
                const translator = window.__vnRevivalTranslator;
                const select = document.querySelector('#vnrevival-translator-love-and-corruption')
                    .shadowRoot.querySelector('.language');
                const failures = [];
                for (const option of select.options) {
                    select.value = option.value;
                    select.dispatchEvent(new Event('change'));
                    for (const name of ['Start', 'Options', 'Credits', 'Changelog', 'Gallery']) {
                        openMenuFixture(name);
                        const roots = [document.querySelector('#passages'), document.querySelector('#menu-dialog')];
                        if (roots.some(root => !root.getBoundingClientRect().height) ||
                            translator.collectVisibleTextNodes({roots, includeCompleted: true}).length) {
                            failures.push([option.value, name]);
                        }
                    }
                }
                select.value = 'es';
                select.dispatchEvent(new Event('change'));
                return failures;
            })()
        """), [])
        evaluate("window.__vnRevivalTranslator.translateScreen()")
        self.assertEqual(evaluate("document.querySelector('#menu-dialog').textContent"), "Confirm menu choice")
        self.assertFalse(evaluate("requests.some(request => /Open .* screen|Confirm menu choice/.test(request.text))"))
        evaluate("""
            document.body.dataset.tags = 'map:Inventory';
            document.querySelector('#menu-dialog').remove();
            const passages = document.querySelector('#passages');
            passages.insertAdjacentHTML('beforeend', `<div class="passage" data-passage="Inventory">
                <p id="first-scene">The wagon leaves town.</p></div>`);
            selectDirectionLanguage('ru');
        """)
        wait_until("document.querySelector('#first-scene')?.textContent === 'ru: The wagon leaves town.'")
        self.assertEqual(evaluate("document.querySelector('[data-passage=Gallery]').textContent.trim()"),
                         "Open Gallery screen")
        evaluate("document.querySelector('[data-passage=Gallery]').remove()")

    def check_character_name(self, evaluate, wait_until):
        evaluate("""
            document.querySelector('#passages .passage').innerHTML = `
                <div id="introNamingContainer"><strong>Your name is</strong>
                    <span id="introNaming"><input class="macro-textbox" value="Kristan">
                    <strong id="surname">Silversword</strong></span>
                </div>`;
            window.nameField = document.querySelector('#introNaming > input');
            window.typeName = value => {
                nameField.value = value;
                nameField.dispatchEvent(new Event('input', {bubbles: true}));
            };
        """)
        wait_until("document.querySelector('#introNaming').dataset.lacDefaultName === 'Кристан' && "
                   "document.querySelector('#surname').textContent === 'Серебряный Меч'")
        self.assertEqual(evaluate("[nameField.value, nameField.defaultValue]"), ["Kristan", "Kristan"])
        self.assertEqual(evaluate("getComputedStyle(nameField.parentElement, '::before').content"), '"Кристан"')
        self.assertEqual(evaluate("nameField.focus(); getComputedStyle(nameField.parentElement, '::before').visibility"),
                         "hidden")
        evaluate("typeName('Mikhail'); nameField.blur();")
        self.assertTrue(evaluate("nameField.value === 'Mikhail' && !nameField.parentElement.dataset.lacDefaultName"))
        evaluate("typeName('Kristan'); window.__vnRevivalTranslator.showOriginal()")
        wait_until("!nameField.parentElement.dataset.lacDefaultName && "
                   "document.querySelector('#surname').textContent === 'Silversword'")
        self.assertEqual(evaluate("nameField.value"), "Kristan")
        evaluate("window.__vnRevivalTranslator.showTranslations()")
        wait_until("nameField.parentElement.dataset.lacDefaultName === 'Кристан'")

    def check_per_language_font_sizes(self, command, evaluate, wait_until):
        def font_controls():
            return evaluate("""
                (() => {
                    const panel = document.querySelector('#vnrevival-translator-love-and-corruption').shadowRoot;
                    return [panel.querySelector('.lacFontSettings').hidden,
                            panel.querySelector('#lac-interface-font-size').value,
                            panel.querySelector('#lac-story-font-size').value];
                })()
            """)

        def wait_for_controls_after_reload():
            command("Page.reload")
            wait_until("!document.querySelector('#font-button') && !!document.querySelector("
                       "'#vnrevival-translator-love-and-corruption')?.shadowRoot.querySelector('.lacFontSettings')")

        command("Emulation.setDeviceMetricsOverride", width=1000, height=600,
                deviceScaleFactor=1, mobile=False)
        evaluate("""
            (() => {
                const panel = document.querySelector('#vnrevival-translator-love-and-corruption').shadowRoot;
                panel.querySelector('.lacFontSettings summary').click();
                window.setGameFontSize = (group, value) => {
                    const select = panel.querySelector('#lac-' + group + '-font-size');
                    select.value = String(value);
                    select.dispatchEvent(new Event('change', {bubbles: true}));
                };
                window.selectFontLanguage = value => {
                    const language = panel.querySelector('.language');
                    language.value = value;
                    language.dispatchEvent(new Event('change'));
                    window.__vnRevivalTranslator.showTranslations();
                };
                document.querySelector('#passages .passage').innerHTML = `
                    <p id="font-prose" style="font-size:25px">The wagon leaves town.
                      <a id="font-inline" href="#origin">The northern road</a></p>
                    <div class="charDialogue">
                      <div class="charDialogue-Name" id="font-speaker" style="font-size:24px">The village guide</div>
                      <div class="charDialogue-Text" id="font-dialogue" style="font-size:22px">The trail is clear.</div>
                    </div>
                    <button id="font-button" style="font-size:3vh !important">Continue the journey</button>`;
                document.body.insertAdjacentHTML('beforeend', `
                    <div id="font-toast" style="position:fixed;top:45vh;right:0;font-size:20px">
                      Supplies are ready.
                      <span id="font-nested" style="display:block">Your pack is full.</span>
                    </div>
                    <div id="font-tooltip" role="tooltip" style="position:fixed;top:55vh;right:0;font-size:20px">
                      Opens the local map.
                    </div>`);
                window.fontProbe = (id, expected) => {
                    const value = parseFloat(getComputedStyle(document.getElementById('font-' + id)).fontSize);
                    return Math.abs(value - expected) < .05;
                };
            })()
        """)
        self.assertEqual(font_controls(), [False, "85", "100"])
        self.assertTrue(evaluate("""
            (() => {
                const panel = document.querySelector('#vnrevival-translator-love-and-corruption').shadowRoot;
                const toggle = panel.querySelector('.interfaceTranslation');
                toggle.checked = true;
                toggle.dispatchEvent(new Event('change'));
                return panel.querySelector('.lacFontSettings summary').textContent.startsWith('Text size')
                    && getComputedStyle(toggle.closest('label')).display === 'none'
                    && panel.querySelector('.quickLanguageLabel').textContent === 'Language';
            })()
        """))
        wait_until("['prose','inline','speaker','dialogue','button','toast','nested','tooltip'].every(id => "
                   "document.getElementById('font-' + id).dataset.vnrevivalLanguage === 'ru')")
        wait_until("fontProbe('button', 15.3)")
        self.assertTrue(evaluate("fontProbe('speaker', 20.4) && fontProbe('toast', 17) && "
                                 "fontProbe('nested', 17) && fontProbe('tooltip', 17)"))
        self.assertTrue(evaluate("fontProbe('prose', 25) && fontProbe('inline', 25) && fontProbe('dialogue', 22)"))

        command("Emulation.setDeviceMetricsOverride", width=1000, height=720,
                deviceScaleFactor=1, mobile=False)
        wait_until("fontProbe('button', 18.36)")
        evaluate("setGameFontSize('interface', 75); setGameFontSize('story', 120)")
        wait_until("fontProbe('button', 16.2) && fontProbe('prose', 30)")
        self.assertTrue(evaluate("fontProbe('dialogue', 26.4) && fontProbe('inline', 30) && "
                                 "fontProbe('speaker', 18) && fontProbe('nested', 15)"))
        evaluate("setGameFontSize('interface', 100)")
        wait_until("fontProbe('button', 21.6) && fontProbe('prose', 30)")
        evaluate("setGameFontSize('interface', 75)")
        wait_until("fontProbe('button', 16.2)")
        evaluate("window.__vnRevivalTranslator.showOriginal()")
        wait_until("fontProbe('button', 21.6) && fontProbe('speaker', 24) && fontProbe('toast', 20) "
                   "&& fontProbe('dialogue', 22) && fontProbe('prose', 25)")
        self.assertEqual(evaluate("document.querySelector('#font-button').style.fontSize"), "3vh")
        evaluate("selectFontLanguage('es')")
        wait_until("document.querySelector('#font-button').dataset.vnrevivalLanguage === 'es'")
        self.assertEqual(font_controls(), [False, "85", "100"])
        wait_until("fontProbe('button', 18.36) && fontProbe('speaker', 20.4) && fontProbe('prose', 25)")
        evaluate("setGameFontSize('interface', 50); setGameFontSize('story', 50)")
        wait_until("fontProbe('button', 10.8) && fontProbe('prose', 12.5)")

        evaluate("selectFontLanguage('es-419')")
        self.assertEqual(font_controls(), [False, "85", "100"])
        evaluate("selectFontLanguage('ru')")
        self.assertEqual(font_controls(), [False, "75", "120"])
        wait_until("document.querySelector('#font-button').dataset.vnrevivalLanguage === 'ru' && "
                   "fontProbe('button', 16.2) && fontProbe('prose', 30)")
        evaluate("selectFontLanguage('en'); setGameFontSize('interface', 50)")
        self.assertTrue(font_controls()[0])
        wait_until("fontProbe('button', 21.6) && fontProbe('prose', 25)")
        self.assertFalse(evaluate("'en' in JSON.parse(localStorage.getItem('love-and-corruption-translator.font-settings.v2'))"))

        evaluate("selectFontLanguage('es')")
        wait_for_controls_after_reload()
        self.assertEqual(font_controls(), [False, "50", "50"])
        evaluate("""
            (() => {
                const panel = document.querySelector('#vnrevival-translator-love-and-corruption').shadowRoot;
                const language = panel.querySelector('.language');
                language.value = 'ru';
                language.dispatchEvent(new Event('change'));
            })()
        """)
        self.assertEqual(font_controls(), [False, "75", "120"])
        evaluate("""
            localStorage.removeItem('love-and-corruption-translator.font-settings.v2');
            localStorage.setItem('love-and-corruption-translator.font-settings.v1',
                JSON.stringify({interface: 80, story: 115}));
        """)
        command("Page.reload")
        wait_until("document.querySelector('#vnrevival-translator-love-and-corruption')?.shadowRoot"
                   ".querySelector('#lac-interface-font-size')?.value === '80'")
        self.assertEqual(font_controls(), [False, "80", "115"])
