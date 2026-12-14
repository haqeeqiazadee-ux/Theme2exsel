"""Real-browser check of the widget in the Donut UK profile over raw CDP (no Runtime.evaluate: DOM + Input only).

Opens its own background tab, never touches the founder's tabs, closes only its own tab.
Usage: python cdp_check.py <port> <url> <out_dir> <name> [--width N] [--ask "question"] [--wait S] [--click-launch]
"""
import argparse
import base64
import json
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ap = argparse.ArgumentParser()
ap.add_argument("port")
ap.add_argument("url")
ap.add_argument("out")
ap.add_argument("name")
ap.add_argument("--width", type=int, default=1280)
ap.add_argument("--height", type=int, default=900)
ap.add_argument("--ask", default="")
ap.add_argument("--wait", type=float, default=25)
ap.add_argument("--click-launch", action="store_true")
ap.add_argument("--load", type=float, default=9)
ap.add_argument("--click-quote", action="store_true")
ap.add_argument("--search-card", action="store_true")
ap.add_argument("--photo", default="")
ap.add_argument("--window", action="store_true", help="size the new window itself (viewport emulation is ignored by this browser)")
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)

ver = json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/json/version", timeout=5))
ws = connect(ver["webSocketDebuggerUrl"], max_size=None, ping_interval=None)
_id = 0


def cmd(method, params=None, sid=None, timeout=60):
    global _id
    _id += 1
    msg = {"id": _id, "method": method, "params": params or {}}
    if sid:
        msg["sessionId"] = sid
    ws.send(json.dumps(msg))
    end = time.time() + timeout
    while time.time() < end:
        m = json.loads(ws.recv(timeout=timeout))
        if m.get("id") == _id:
            if "error" in m:
                raise RuntimeError(f"{method}: {m['error'].get('message')}")
            return m.get("result", {})
    raise TimeoutError(method)


def node(sid, sel):
    root = cmd("DOM.getDocument", {"depth": 0}, sid)["root"]["nodeId"]
    return cmd("DOM.querySelector", {"nodeId": root, "selector": sel}, sid).get("nodeId", 0)


def html(sid, sel):
    n = node(sid, sel)
    return cmd("DOM.getOuterHTML", {"nodeId": n}, sid)["outerHTML"] if n else ""


def centre(sid, sel):
    n = node(sid, sel)
    if not n:
        return None
    cmd("DOM.scrollIntoViewIfNeeded", {"nodeId": n}, sid)
    q = cmd("DOM.getBoxModel", {"nodeId": n}, sid)["model"]["content"]
    return (q[0] + q[4]) / 2, (q[1] + q[5]) / 2


def click(sid, sel):
    c = centre(sid, sel)
    if not c:
        return False
    for kind in ("mousePressed", "mouseReleased"):
        cmd("Input.dispatchMouseEvent", {"type": kind, "x": c[0], "y": c[1], "button": "left", "clickCount": 1}, sid)
    return True


def shot(sid, name):
    try:
        png = cmd("Page.captureScreenshot", {"format": "png"}, sid, timeout=20)["data"]
    except Exception as exc:  # a tab that is not painted cannot be captured; the DOM checks still stand
        return "no screenshot: " + type(exc).__name__
    p = out / f"{name}.png"
    p.write_bytes(base64.b64decode(png))
    return str(p)


res = {"url": a.url, "width": a.width}
# Only the tab created on the next line is ever closed (in the finally block). A tab left by an earlier, interrupted
# run is not touched: its ownership cannot be proved from its address.
tid = cmd("Target.createTarget", {"url": "about:blank", "newWindow": True, "background": True})["targetId"]
try:
    sid = cmd("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
    cmd("Page.enable", sid=sid)
    cmd("DOM.enable", sid=sid)
    cmd("Emulation.setDeviceMetricsOverride", {"width": a.width, "height": a.height, "deviceScaleFactor": 1, "mobile": a.width < 700}, sid)
    cmd("Emulation.setFocusEmulationEnabled", {"enabled": True}, sid)
    if a.window:
        wid = cmd("Browser.getWindowForTarget", {"targetId": tid})["windowId"]
        cmd("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
        cmd("Browser.setWindowBounds", {"windowId": wid, "bounds": {"width": a.width, "height": a.height}})
    cmd("Page.navigate", {"url": a.url}, sid)
    time.sleep(a.load)
    res["script_tag"] = bool(node(sid, "script#envision-assistant-widget-js"))
    res["config_tag"] = bool(node(sid, "script#envision-assistant-widget-js-before"))
    res["ask_button"] = bool(node(sid, "form.hd__search button.t2xw-ask"))
    res["slot"] = bool(node(sid, "#assistant-slot"))
    res["template"] = bool(node(sid, "template#t2xw-panel"))
    res["launch"] = bool(node(sid, "#as-launch"))
    res["photo_button"] = bool(node(sid, "#as-form .t2xw-cam"))
    res["mic_button"] = bool(node(sid, "#as-form .t2xw-mic"))
    res["disclosure"] = bool(node(sid, "#as-panel .t2xw-disc"))
    res["shot_page"] = shot(sid, a.name + "_page")
    if a.search_card:
        res["card_before_touch"] = html(sid, "section.t2xw-sa")[:160]
        for x in (300, 320, 340):
            cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": 400}, sid)
        time.sleep(a.wait)
        card = html(sid, "section.t2xw-sa")
        (out / f"{a.name}_card.html").write_text(card, encoding="utf-8")
        res["card_chars"] = len(card)
        res["card_answer"] = "t2xw-ans" in card
        res["card_links"] = card.count("<li>")
        res["card_parent_is_results"] = bool(node(sid, "#results > section.t2xw-sa"))
        res["shot_card"] = shot(sid, a.name + "_card")
    if a.photo:
        click(sid, "#as-launch")
        time.sleep(1)
        n = node(sid, '#as-form input[type="file"]')
        res["file_input"] = bool(n)
        if n:
            cmd("DOM.setFileInputFiles", {"files": [a.photo], "nodeId": n}, sid)
            time.sleep(a.wait)
            log = html(sid, "#as-log")
            (out / f"{a.name}_log.html").write_text(log, encoding="utf-8")
            res["photo_question"] = "You sent a photo" in log
            res["ocr_library_loaded"] = bool(node(sid, 'script[src*="envision-assistant-ocr/tesseract.min.js"]'))
            res["answers"] = log.count("t2xw-ans")
            res["cards"] = log.count('class="t2xw-card"')
            res["shot_photo"] = shot(sid, a.name + "_photo")
    if a.click_launch:
        res["launch_clicked"] = click(sid, "#as-launch")
        time.sleep(1)
        res["shot_panel"] = shot(sid, a.name + "_panel")
    if a.ask:
        if a.click_launch and node(sid, "#as-q"):
            click(sid, "#as-q")
            cmd("Input.insertText", {"text": a.ask}, sid)
            for kind in ("keyDown", "keyUp"):
                cmd("Input.dispatchKeyEvent", {"type": kind, "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13, "text": "\r" if kind == "keyDown" else ""}, sid)
        else:
            click(sid, "form.hd__search input[type=search]")
            cmd("Input.insertText", {"text": a.ask}, sid)
            res["ask_clicked"] = click(sid, "form.hd__search button.t2xw-ask")
        time.sleep(a.wait)
        log = html(sid, "#as-log")
        (out / f"{a.name}_log.html").write_text(log, encoding="utf-8")
        res["log_chars"] = len(log)
        res["answers"] = log.count("t2xw-ans")
        res["cards"] = log.count('class="t2xw-card"')
        res["theme_fallback"] = "as__a t2xw" not in log and "as__a" in log
        res["shot_answer"] = shot(sid, a.name + "_answer")
        if a.click_quote:
            res["quote_clicked"] = click(sid, "#as-log .t2xw-acts button")
            time.sleep(12)
            log = html(sid, "#as-log")
            (out / f"{a.name}_log_after_quote.html").write_text(log, encoding="utf-8")
            res["quote_done_text"] = "Added to your quote list" in log
            res["quote_count"] = html(sid, "#quote-count")[:80]
            res["shot_quote"] = shot(sid, a.name + "_quote")
finally:
    try:
        cmd("Target.closeTarget", {"targetId": tid})
    except Exception:
        pass
    ws.close()
print(json.dumps(res))
