"""Check rendered PicShare pages in an installed Chrome or Edge browser.

The review uses a temporary database and never opens the project's database.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def find_browser():
    if os.name == "nt":
        edge = Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_file():
            return str(edge)
    names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
             "msedge", "microsoft-edge", "chrome")
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    locations = [
        Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "C:/Users/Default/AppData/Local")) / "Google/Chrome/Application/chrome.exe",
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
    ]
    return next((str(path) for path in locations if path.is_file()), None)


PROBE = """<!doctype html><html><head><meta charset="utf-8"></head>
<body><iframe id="page" title="Visual review" style="border:0;height:900px"></iframe>
<pre id="result">Running</pre>
<script>
const cases = [
  {path: '/', width: 1280, selector: '.feed-layout'},
  {path: '/', width: 390, selector: '.feed-layout'},
  {path: '/login', width: 1280, selector: '.form-panel'},
  {path: '/register', width: 390, selector: '.form-panel'},
  {path: '/profile/1', width: 1280, selector: '.profile-cover'},
  {path: '/post/1', width: 390, selector: '.card'},
  {path: '/__visual_review/login', width: 1280, selector: '.feed-layout'},
  {path: '/following', width: 390, selector: '.feed-layout'},
  {path: '/create_post', width: 1280, selector: '.form-panel'},
  {path: '/edit_profile', width: 390, selector: '.form-panel'},
  {path: '/notifications', width: 390, selector: '.side-panel'},
  {path: '/profile/1/connections/followers', width: 390, selector: '.connections-panel'},
  {path: '/profile/1/connections/friends', width: 1280, selector: '.connections-panel'},
  {path: '/search?username=visual_demo', width: 390, selector: '.search-page'}
];
const frame = document.getElementById('page');
const results = [];
async function review() {
  for (const item of cases) {
    try {
      frame.style.width = item.width + 'px';
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error('Page load timed out')), 10000);
        frame.onload = () => { clearTimeout(timer); resolve(); };
        frame.src = item.path;
      });
      const doc = frame.contentDocument;
      const win = frame.contentWindow;
      const style = doc.querySelector('link[data-site-style]');
      const brand = doc.querySelector('.brand-mark');
      const target = doc.querySelector(item.selector);
      const theme = doc.querySelector('.theme-toggle');
      const background = win.getComputedStyle(doc.body).backgroundColor;
      const checks = {
        stylesheet: Boolean(style && style.sheet && style.sheet.cssRules.length),
        brand: Boolean(brand && win.getComputedStyle(brand).backgroundImage !== 'none'),
        page: Boolean(target),
        background: background !== 'rgba(0, 0, 0, 0)' && background !== 'transparent',
      };
      if (target && item.selector === '.feed-layout') {
        checks.layout = win.getComputedStyle(target).display === (item.width > 800 ? 'grid' : 'block');
      }
      if (target && item.selector === '.form-panel') {
        checks.form = parseFloat(win.getComputedStyle(target).borderTopLeftRadius) > 0;
      }
      if (item.path === '/create_post') {
        const zone = doc.querySelector('.drop-zone');
        checks.dropZone = Boolean(zone && win.getComputedStyle(zone).borderTopStyle === 'dashed');
        const source = doc.createElement('canvas');
        source.width = 120; source.height = 80;
        const blob = await new Promise(resolve => source.toBlob(resolve, 'image/png'));
        const transfer = new win.DataTransfer();
        transfer.items.add(new win.File([blob], 'sample.png', {type: 'image/png'}));
        transfer.items.add(new win.File([blob], 'second.png', {type: 'image/png'}));
        transfer.items.add(new win.File([blob], 'third.png', {type: 'image/png'}));
        const input = doc.querySelector('#file');
        input.files = transfer.files;
        input.dispatchEvent(new win.Event('change'));
        await new Promise(resolve => setTimeout(resolve, 300));
        const preview = doc.querySelector('[data-preview]');
        checks.preview = !doc.querySelector('[data-editor-panel]').hidden && preview.width > 0;
        checks.multiple = doc.querySelectorAll('.photo-thumb').length === 3;
        doc.querySelector('[data-rotate]').click();
        checks.rotate = preview.height > preview.width;
        const ratio = doc.querySelector('[data-ratio]');
        ratio.value = '1';
        ratio.dispatchEvent(new win.Event('input'));
        checks.crop = preview.width === preview.height;
      }
      if (item.path === '/post/1') checks.comments = Boolean(doc.querySelector('#comments'));
      if (item.path === '/') {
        checks.collection = Boolean(doc.querySelector('.topic-tag') && doc.querySelector('.collection-title'));
        const gallery = doc.querySelector('[data-gallery]');
        if (gallery) {
          gallery.querySelector('[data-gallery-next]').click();
          checks.gallery = gallery.querySelector('[data-gallery-count]').textContent.startsWith('2 /');
          gallery.querySelector('[data-gallery-prev]').click();
        } else checks.gallery = false;
        const search = doc.querySelector('[data-people-search] input');
        search.focus();
        search.value = 'visual_demo';
        search.dispatchEvent(new win.Event('input', { bubbles: true }));
        await new Promise(resolve => setTimeout(resolve, 700));
        checks.suggestions = Boolean(!doc.querySelector('#search-suggestions').hidden &&
          doc.querySelector('#search-suggestions [role="option"]'));
        search.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
        checks.dismissSuggestions = doc.querySelector('#search-suggestions').hidden;
      }
      if (theme) {
        const before = doc.documentElement.dataset.theme;
        theme.click();
        checks.theme = doc.documentElement.dataset.theme !== before &&
          win.getComputedStyle(doc.body).backgroundColor !== background;
        theme.click();
      } else {
        checks.theme = false;
      }
      results.push({path: item.path, width: item.width, checks});
    } catch (error) {
      results.push({path: item.path, width: item.width, error: String(error)});
    }
  }
  document.getElementById('result').textContent = JSON.stringify(results);
  document.title = 'Visual review complete';
  await fetch('/__visual_review/result', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(results)
  });
}
review();
</script></body></html>"""

PREVIEW = """<!doctype html><html><head><meta charset="utf-8">
<style>
body { margin: 0; padding: 18px; background: #dcdce7; color: #242239; font: 16px system-ui; }
main { display: flex; align-items: flex-start; gap: 20px; }
section { flex: none; } h2 { margin: 0 0 10px; font-size: 16px; }
iframe { border: 0; border-radius: 12px; background: white; }
</style></head><body><main>
<section><h2>Desktop · 940 px</h2><iframe title="Desktop" width="940" height="920" src="/"></iframe></section>
<section><h2>Mobile · dark</h2><iframe title="Mobile" width="390" height="844" src="/"
onload="this.contentDocument.querySelector('.theme-toggle')?.click()"></iframe></section>
</main></body></html>"""

EDITOR_PREVIEW = """<!doctype html><html><head><meta charset="utf-8">
<style>
body { margin: 0; padding: 18px; background: #dcdce7; color: #242239; font: 16px system-ui; }
main { display: flex; align-items: flex-start; gap: 20px; }
h2 { margin: 0 0 10px; font-size: 16px; }
iframe { border: 0; border-radius: 12px; background: white; }
</style></head><body><main>
<section><h2>Редактор фотографии</h2><iframe title="Редактор" width="700" height="950"
src="/__visual_review/login?view=editor" onload="populate(this)"></iframe></section>
<section><h2>Личный профиль</h2><iframe title="Профиль" width="680" height="950"
src="/__visual_review/login?view=profile"></iframe></section>
</main><script>
function populate(frame) {
  const doc = frame.contentDocument;
  const input = doc.querySelector('#file');
  if (!input) return;
  const canvas = doc.createElement('canvas');
  canvas.width = 800; canvas.height = 500;
  const ctx = canvas.getContext('2d');
  const gradient = ctx.createLinearGradient(0, 0, 0, 500);
  gradient.addColorStop(0, '#554199'); gradient.addColorStop(1, '#f4a594');
  ctx.fillStyle = gradient; ctx.fillRect(0, 0, 800, 500);
  ctx.fillStyle = '#f9dc9d'; ctx.beginPath(); ctx.arc(590, 150, 48, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#504886'; ctx.beginPath(); ctx.moveTo(0, 430);
  ctx.lineTo(220, 180); ctx.lineTo(430, 390); ctx.lineTo(610, 245); ctx.lineTo(800, 420);
  ctx.lineTo(800, 500); ctx.lineTo(0, 500); ctx.fill();
  canvas.toBlob(blob => {
    const transfer = new frame.contentWindow.DataTransfer();
    transfer.items.add(new frame.contentWindow.File([blob], 'preview.png', {type: 'image/png'}));
    input.files = transfer.files;
    input.dispatchEvent(new frame.contentWindow.Event('change'));
  }, 'image/png');
}
</script></body></html>"""

SEARCH_PREVIEW = """<!doctype html><html><head><meta charset="utf-8">
<style>
body { margin: 0; padding: 18px; background: #dcdce7; color: #242239; font: 16px system-ui; }
main { display: flex; align-items: flex-start; gap: 20px; }
h2 { margin: 0 0 10px; font-size: 16px; }
iframe { border: 0; border-radius: 12px; background: white; }
</style></head><body><main>
<section><h2>Результаты поиска</h2><iframe title="Результаты" width="920" height="950"
src="/search?username=visual_demo"></iframe></section>
<section><h2>Подсказки</h2><iframe title="Подсказки" width="420" height="950" src="/"
onload="const input = this.contentDocument.querySelector('[data-people-search] input'); input.focus(); input.value = 'visual'; input.dispatchEvent(new this.contentWindow.Event('input', {bubbles:true}))"></iframe></section>
</main></body></html>"""


def start_browser(browser, profile, arguments):
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    command = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
               "--no-default-browser-check", f"--user-data-dir={profile}", *arguments]
    return subprocess.Popen(command, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=flags)


def stop_browser(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def capture_preview(browser, profile, url, destination):
    # Capture through DevTools so the browser never writes to a Windows path
    # containing non-ASCII characters.
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    process = start_browser(browser, profile, [f"--remote-debugging-port={port}",
                            "--window-size=1440,1000", "about:blank"])
    try:
        deadline = time.monotonic() + 20
        target = None
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as response:
                    target = next(item for item in json.load(response) if item["type"] == "page")
                break
            except (OSError, ValueError, StopIteration):
                time.sleep(0.2)
        if not target:
            return False
        from urllib.parse import urlsplit
        endpoint = urlsplit(target["webSocketDebuggerUrl"])
        with socket.create_connection((endpoint.hostname, endpoint.port), timeout=20) as connection:
            key = base64.b64encode(os.urandom(16)).decode()
            handshake = (f"GET {endpoint.path} HTTP/1.1\r\nHost: {endpoint.netloc}\r\n"
                         f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                         f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
            connection.sendall(handshake.encode())
            headers = b""
            while not headers.endswith(b"\r\n\r\n"):
                headers += connection.recv(1)
                if not headers or len(headers) > 16384:
                    return False
            expected = base64.b64encode(hashlib.sha1(
                (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
            if b" 101 " not in headers or expected not in headers:
                return False

            def read_bytes(size):
                data = bytearray()
                while len(data) < size:
                    chunk = connection.recv(size - len(data))
                    if not chunk:
                        raise ConnectionError("Browser connection closed")
                    data.extend(chunk)
                return bytes(data)

            def command(number, method, params):
                payload = json.dumps({"id": number, "method": method, "params": params}).encode()
                mask = os.urandom(4)
                size = len(payload)
                length = (bytes([size | 128]) if size < 126 else
                          b"\xfe" + struct.pack("!H", size) if size < 65536 else
                          b"\xff" + struct.pack("!Q", size))
                connection.sendall(b"\x81" + length + mask +
                                   bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload)))
                while True:
                    message = bytearray()
                    while True:
                        first, second = read_bytes(2)
                        size = second & 127
                        if size == 126:
                            size = struct.unpack("!H", read_bytes(2))[0]
                        elif size == 127:
                            size = struct.unpack("!Q", read_bytes(8))[0]
                        message.extend(read_bytes(size))
                        if first & 128:
                            break
                    result = json.loads(message)
                    if result.get("id") == number:
                        if "error" in result:
                            raise RuntimeError(result["error"])
                        return result["result"]

            command(1, "Page.enable", {})
            command(2, "Emulation.setDeviceMetricsOverride",
                    {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
            command(3, "Page.navigate", {"url": url})
            command(4, "Runtime.evaluate", {"expression":
                    "new Promise(resolve => { const wait = () => { const frames = [...document.querySelectorAll('iframe')]; "
                    "if (frames.length === 2 && frames.every(f => f.contentDocument?.readyState === 'complete' && "
                    "f.contentDocument.querySelector('.brand-mark'))) setTimeout(resolve, 500); else setTimeout(wait, 100); }; wait(); })",
                    "awaitPromise": True})
            shot = command(5, "Page.captureScreenshot", {"format": "png"})
            destination.write_bytes(base64.b64decode(shot["data"]))
            return True
    finally:
        stop_browser(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Path to Chrome or Edge executable")
    parser.add_argument("--output", default=str(ROOT / "artifacts/visual"))
    args = parser.parse_args()
    browser = args.browser or find_browser()
    if not browser:
        print("Chrome or Edge was not found. Pass --browser PATH.", file=sys.stderr)
        return 2
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="picshare-review-", ignore_cleanup_errors=True) as temp:
        os.environ["DATABASE_PATH"] = str(Path(temp) / "review.db")
        os.environ["SECRET_KEY"] = secrets.token_hex(32)
        os.environ["PICSHARE_SKIP_GALLERY"] = "1"
        os.environ["PICSHARE_SKIP_COLLECTION"] = "1"
        sys.path.insert(0, str(ROOT))
        from flask import redirect, request, url_for
        from flask_login import login_user
        from werkzeug.serving import make_server
        from main import app
        from data import db_session
        from data.users import User
        from data.posts import Post, PostImage, PostAttribution
        from data.social import Follow
        probe_done = threading.Event()
        probe_results = []

        with db_session.create_session() as db:
            user = User(name="Анна", surname="Речная", username="visual_demo",
                        email="visual@example.test", avatar_url="")
            user.set_password(secrets.token_urlsafe(24))
            db.add(user)
            db.flush()
            friend = User(name="Мира", surname="Лесная", username="mira_frames",
                          email="friend@example.test", avatar_url="")
            db.add(friend)
            db.flush()
            db.add_all([Follow(follower_id=user.id, following_id=friend.id),
                        Follow(follower_id=friend.id, following_id=user.id)])
            post = Post(user_id=user.id, text="Пейзаж на закате", image_url="/art/0.svg")
            db.add(post)
            db.flush()
            db.add_all(PostImage(post_id=post.id, position=i, image_url=f"/art/{i}.svg") for i in range(3))
            collection = Post(user_id=user.id, text="Звёздные дюны Сахары\n\nПесчаные гряды в пустыне.",
                              image_url="/static/gallery/nasa/001.jpg")
            db.add(collection)
            db.flush()
            db.add(PostAttribution(post_id=collection.id, credit="NASA/JPL-Caltech",
                                   source="https://images.nasa.gov/details/PIA17411", category="Земля"))
            db.commit()

        @app.get("/__visual_review")
        def visual_probe():
            return PROBE

        @app.get("/__visual_review/preview")
        def visual_preview():
            return PREVIEW

        @app.get("/__visual_review/editor-preview")
        def editor_preview():
            return EDITOR_PREVIEW

        @app.get("/__visual_review/search-preview")
        def search_preview():
            return SEARCH_PREVIEW

        @app.post("/__visual_review/result")
        def visual_result():
            probe_results.extend(request.get_json())
            probe_done.set()
            return "", 204

        @app.get("/__visual_review/login")
        def visual_login():
            with db_session.create_session() as db:
                login_user(db.get(User, 1))
            if request.args.get("view") == "editor":
                return redirect(url_for("create_post"))
            if request.args.get("view") == "profile":
                return redirect(url_for("profile", user_id=1))
            return redirect(url_for("base"))

        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            process = start_browser(browser, str(Path(temp) / "probe-profile"),
                                    [origin + "/__visual_review"])
            try:
                probe_done.wait(timeout=45)
                checks = list(probe_results)
            finally:
                stop_browser(process)
            (output / "report.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
            failures = [case for case in checks if "error" in case or not all(case.get("checks", {}).values())]
            if len(checks) != 14 or failures:
                print("Visual checks failed. See", output / "report.json", file=sys.stderr)
                return 1
            screenshot = output / "desktop-mobile.png"
            screenshot.unlink(missing_ok=True)
            temporary_image = Path(temp) / "preview.png"
            if not capture_preview(browser, str(Path(temp) / "preview-profile"),
                                   origin + "/__visual_review/preview", temporary_image):
                print("Screenshot failed:", screenshot, file=sys.stderr)
                return 1
            shutil.copyfile(temporary_image, screenshot)
            editor_image = Path(temp) / "editor.png"
            if not capture_preview(browser, str(Path(temp) / "editor-profile"),
                                   origin + "/__visual_review/editor-preview", editor_image):
                print("Editor screenshot failed.", file=sys.stderr)
                return 1
            shutil.copyfile(editor_image, output / "editor-friends.png")
            search_image = Path(temp) / "search.png"
            if not capture_preview(browser, str(Path(temp) / "search-profile"),
                                   origin + "/__visual_review/search-preview", search_image):
                print("Search screenshot failed.", file=sys.stderr)
                return 1
            shutil.copyfile(search_image, output / "search.png")
            print("Visual checks passed. Screenshots:", output)
            return 0
        finally:
            server.shutdown()
            thread.join(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
