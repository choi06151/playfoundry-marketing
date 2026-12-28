"""Gameplay capture of a web build: a headless browser plays it, the screen is encoded while it runs.

The build folder is only read (served over 127.0.0.1). Input comes from a scenario file, so a capture can be repeated.
Frames go straight into ffmpeg; nothing but the finished video and the requested screenshots is written.
The log next to the video records every input with its video time: these are inputs, not events reported by the game.
"""
from __future__ import annotations

import asyncio
import base64
import functools
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import websockets

from .common import VERSION, StudioError, now, probe, read_json, sha256, tool, write_json

BROWSERS = [
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
]
ACTIONS = {"click", "screenshot", "mark"}


def browser_path() -> str:
    for candidate in [os.environ.get("MARKETINGSTUDIO_BROWSER"), *BROWSERS, shutil.which("chromium"), shutil.which("google-chrome")]:
        if candidate and Path(candidate).is_file():
            return candidate
    raise StudioError("BROWSER_MISSING", "no Edge or Chrome found; set MARKETINGSTUDIO_BROWSER", "unavailable")


def timeline(scenario: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand repeating actions into one sorted list of single actions."""
    duration = float(scenario["duration_seconds"])
    events: list[dict[str, Any]] = []
    for a in scenario.get("actions", []):
        if a["action"] not in ACTIONS:
            raise StudioError("UNKNOWN_ACTION", f"unknown capture action '{a['action']}'", "validation")
        if "every" in a:
            t = float(a.get("from", 0))
            while t <= min(float(a.get("to", duration)), duration):
                events.append({**a, "t": round(t, 3)})
                t += float(a["every"])
        else:
            events.append({**a, "t": float(a["t"])})
    return sorted((e for e in events if e["t"] <= duration), key=lambda e: e["t"])


class _Quiet(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".wasm": "application/wasm", ".js": "text/javascript"}

    def log_message(self, *args):
        pass


class _Page:
    """Minimal Chrome DevTools Protocol client for one tab."""

    def __init__(self, socket):
        self.socket, self.next_id, self.waiting, self.handlers = socket, 0, {}, {}
        self.reader = asyncio.create_task(self._read())

    async def _read(self):
        async for raw in self.socket:
            message = json.loads(raw)
            if "id" in message:
                future = self.waiting.pop(message["id"], None)
                if future and not future.done():
                    future.set_result(message)
            elif handler := self.handlers.get(message.get("method")):
                handler(message["params"])

    async def call(self, method: str, **params) -> dict:
        self.next_id += 1
        future = asyncio.get_running_loop().create_future()
        self.waiting[self.next_id] = future
        await self.socket.send(json.dumps({"id": self.next_id, "method": method, "params": params}))
        reply = await asyncio.wait_for(future, 60)
        if "error" in reply:
            raise StudioError("BROWSER_PROTOCOL", f"{method}: {reply['error'].get('message')}", "tool_failure")
        return reply.get("result", {})

    async def evaluate(self, expression: str):
        return (await self.call("Runtime.evaluate", expression=expression, returnByValue=True))["result"].get("value")

    async def click(self, x: float, y: float, hold: float = 0.05):
        """One press and release. The pauses give the game a frame to see each step: without them a following
        pointer move lands in the same frame as the release and the click is lost."""
        await self.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        await asyncio.sleep(0.04)
        await self.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
        await asyncio.sleep(hold)                                     # the game reads input once per frame
        await self.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)
        await asyncio.sleep(0.04)


class _Encoder:
    """Turns irregular screencast frames into a constant frame rate video."""

    def __init__(self, out: Path, fps: int):
        self.fps, self.written, self.received, self.last, self.start = fps, 0, 0, None, None
        self.part = out.with_name(out.stem + ".part.mp4")
        self.process = subprocess.Popen(
            [tool("ffmpeg"), "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
             "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-movflags", "+faststart", str(self.part)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    def fill(self, until: float):
        """Repeat the last frame up to this video time."""
        while self.last and self.written < int(until * self.fps):
            self.process.stdin.write(self.last)
            self.written += 1

    def add(self, jpeg: bytes, stamp: float):
        if self.start is None:
            self.start = stamp
        self.fill(stamp - self.start)
        self.last = jpeg
        self.received += 1

    def finish(self, duration: float, out: Path):
        self.fill(duration)
        self.process.stdin.close()
        error = self.process.stderr.read().decode("utf-8", "replace")
        if self.process.wait(timeout=120) or not self.written:
            raise StudioError("ENCODE_FAILED", f"ffmpeg could not write the recording: {error[-300:]}", "tool_failure")
        os.replace(self.part, out)


async def _record(port: int, scenario: dict, url: str, out: Path, shots: Path) -> dict[str, Any]:
    import urllib.request

    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=30) as reply:
        target = next(t for t in json.load(reply) if t["type"] == "page")
    width, height = scenario.get("viewport", [1280, 720])
    scale = float(scenario.get("scale", 1.5))
    async with websockets.connect(target["webSocketDebuggerUrl"], max_size=None) as socket:
        page = _Page(socket)
        await page.call("Page.enable")
        await page.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale, mobile=False)
        await page.call("Page.navigate", url=url)
        ready = scenario.get("ready_script", "(()=>{const b=document.querySelector('#unity-loading-bar');return !!b&&b.style.display==='none'})()")
        deadline = time.monotonic() + float(scenario.get("load_timeout_seconds", 90))
        while not await page.evaluate(ready):
            if time.monotonic() > deadline:
                raise StudioError("GAME_DID_NOT_LOAD", "the build did not finish loading in time", "timeout")
            await asyncio.sleep(0.5)
        # Show the game canvas over the whole viewport; the template page around it is not part of the game.
        await page.evaluate("(()=>{const c=document.querySelector('canvas');if(!c)return;document.body.appendChild(c);"
                            "c.style.cssText='position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:99999';"
                            "document.body.style.overflow='hidden'})()")
        await asyncio.sleep(float(scenario.get("settle_seconds", 3)))

        encoder = _Encoder(out, int(scenario.get("target_fps", 30)))
        began = time.monotonic()

        def on_frame(params):
            encoder.add(base64.b64decode(params["data"]), params["metadata"]["timestamp"])
            asyncio.create_task(page.call("Page.screencastFrameAck", sessionId=params["sessionId"]))

        page.handlers["Page.screencastFrame"] = on_frame
        await page.call("Page.startScreencast", format="jpeg", quality=92, everyNthFrame=int(scenario.get("every_nth_frame", 2)))
        log, screenshots = [], []
        duration = float(scenario["duration_seconds"])
        for event in timeline(scenario):
            wait = began + event["t"] - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            at = round(time.monotonic() - began, 3)
            if at > duration:
                break
            if event["action"] == "click":
                await page.click(event["x"], event["y"])
            elif event["action"] == "screenshot":
                data = (await page.call("Page.captureScreenshot", format="png"))["data"]
                path = shots / f"{event['name']}.png"
                path.write_bytes(base64.b64decode(data))
                screenshots.append({"name": event["name"], "t": at, "file": str(path)})
            if label := event.get("label"):
                log.append({"t": at, "label": label, "action": event["action"]})
        await asyncio.sleep(max(0.0, began + duration - time.monotonic()))
        await page.call("Page.stopScreencast")
        page.handlers.clear()
        encoder.finish(time.monotonic() - began, out)
        page.reader.cancel()
    return {"events": log, "screenshots": screenshots, "source_frames": encoder.received,
            "effective_fps": round(encoder.received / duration, 1), "viewport": [width, height], "scale": scale}


def capture(scenario_file: Path | str, out_dir: Path, *, base: Path | None = None) -> dict[str, Any]:
    """Run one scenario and write <capture_id>.mp4, screenshots and <capture_id>.capture.json."""
    scenario_file = Path(scenario_file).resolve()
    scenario = read_json(scenario_file)
    for key in ("capture_id", "project_id", "web_build", "duration_seconds"):
        if key not in scenario:
            raise StudioError("BAD_SCENARIO", f"the scenario needs '{key}'", "validation")
    build = Path(scenario["web_build"])
    if not build.is_absolute():
        build = (base or scenario_file.parent) / build
    if not (build / "index.html").is_file():
        raise StudioError("BUILD_NOT_FOUND", f"no index.html in {build}", "not_found")
    timeline(scenario)                                                 # reject a bad scenario before starting anything
    out_dir.mkdir(parents=True, exist_ok=True)
    shots = out_dir / "screenshots"
    shots.mkdir(exist_ok=True)
    video = out_dir / f"{scenario['capture_id']}.mp4"

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(build)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    profile = Path(tempfile.mkdtemp(prefix="ms-capture-"))             # a new profile: the capture starts from a fresh save
    browser = None
    try:
        browser = subprocess.Popen(
            [browser_path(), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={profile}", "--no-first-run",
             "--mute-audio", "--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--hide-scrollbars",
             "--disable-background-timer-throttling", "--disable-extensions", "--disable-sync", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        active = profile / "DevToolsActivePort"
        deadline = time.monotonic() + 30
        while not (active.is_file() and active.read_text().strip()):
            if time.monotonic() > deadline or browser.poll() is not None:
                raise StudioError("BROWSER_DID_NOT_START", "the headless browser did not start", "unavailable")
            time.sleep(0.2)
        port = int(active.read_text().splitlines()[0])
        url = f"http://127.0.0.1:{server.server_port}/index.html"
        session = asyncio.run(_record(port, scenario, url, video, shots))
    finally:
        if browser and browser.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(browser.pid)], capture_output=True) if os.name == "nt" else browser.kill()
        server.shutdown()
        server.server_close()
        for _ in range(10):
            shutil.rmtree(profile, ignore_errors=True)
            if not profile.exists():
                break
            time.sleep(0.5)

    facts = probe(video)
    record = {
        "capture_id": scenario["capture_id"], "project_id": scenario["project_id"], "captured_at": now(),
        "tool": f"marketingstudio {VERSION} capture", "capture_type": "gameplay",
        "source_build": str(build.resolve()),
        "build_id": sha256(next(iter(sorted((build / "Build").glob("*.data*"))), build / "index.html")),
        "input_method": "automated mouse input from the scenario file", "hud_mode": scenario.get("hud_mode", "normal"),
        "modifications": "none: unmodified build; the surrounding web page is hidden",
        "scenario": str(scenario_file), "video": str(video), "video_facts": facts, "audio": "not captured",
        **session,
    }
    write_json(out_dir / f"{scenario['capture_id']}.capture.json", record)
    return record
