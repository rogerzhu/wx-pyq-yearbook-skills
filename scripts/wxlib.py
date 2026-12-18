"""Helpers to find, capture and drive the WeChat macOS client window.

Requires the host process to have Screen Recording (capture) and, for
scrolling, Accessibility (synthetic events) permission.
"""
import time
import Quartz
import AppKit
from Quartz import (
    CGWindowListCopyWindowInfo,
    kCGWindowListOptionAll,
    kCGWindowListExcludeDesktopElements,
    kCGNullWindowID,
    kCGWindowListOptionIncludingWindow,
    kCGWindowImageBoundsIgnoreFraming,
    CGWindowListCreateImage,
    CGRectNull,
    CGEventCreateScrollWheelEvent,
    CGEventCreateMouseEvent,
    CGEventPost,
    kCGHIDEventTap,
    kCGScrollEventUnitPixel,
)

WECHAT_OWNERS = ("微信", "WeChat")


def wechat_windows(min_size=(200, 200)):
    """Return list of dicts describing WeChat-owned windows, biggest first."""
    wl = CGWindowListCopyWindowInfo(
        kCGWindowListOptionAll | kCGWindowListExcludeDesktopElements,
        kCGNullWindowID,
    )
    out = []
    for w in wl:
        owner = w.get("kCGWindowOwnerName", "") or ""
        if not any(o.lower() in owner.lower() for o in WECHAT_OWNERS):
            continue
        b = w.get("kCGWindowBounds") or {}
        wid_, hei = int(b.get("Width", 0)), int(b.get("Height", 0))
        if wid_ < min_size[0] or hei < min_size[1]:
            continue
        if w.get("kCGWindowLayer", 0) != 0:
            continue
        out.append(
            {
                "id": w.get("kCGWindowNumber"),
                "name": w.get("kCGWindowName", "") or "",
                "x": int(b.get("X", 0)),
                "y": int(b.get("Y", 0)),
                "w": wid_,
                "h": hei,
            }
        )
    out.sort(key=lambda d: d["w"] * d["h"], reverse=True)
    return out


def capture_window(win_id, path):
    """Capture a single window to a PNG file. Returns (w, h) or raises."""
    img = CGWindowListCreateImage(
        CGRectNull, kCGWindowListOptionIncludingWindow, win_id,
        kCGWindowImageBoundsIgnoreFraming,
    )
    if img is None:
        raise RuntimeError(
            f"capture returned None for window {win_id} — "
            "host app likely lacks Screen Recording permission"
        )
    rep = AppKit.NSBitmapImageRep.alloc().initWithCGImage_(img)
    data = rep.representationUsingType_properties_(
        AppKit.NSBitmapImageFileTypePNG, {}
    )
    data.writeToFile_atomically_(path, True)
    return (Quartz.CGImageGetWidth(img), Quartz.CGImageGetHeight(img))


def activate_wechat():
    """Bring WeChat to the foreground (best effort)."""
    apps = AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(
        "com.tencent.xinWeChat"
    )
    if apps:
        app = apps[0]
        app.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
        return True
    return False


def scroll_at(x, y, dy_pixels, pause=0.0):
    """Post a scroll-wheel event at (x, y).

    Sign convention (matches SKILL / capture defaults):
      negative dy → toward older Moments (feed scrolls down)
      positive dy → toward newer content
    Large |dy| is split into ≤240px chunks; remainder is kept.
    """
    remaining = abs(dy_pixels)
    sign = 1 if dy_pixels > 0 else -1
    while remaining > 0:
        chunk = min(240, remaining) * sign
        remaining -= abs(chunk)
        ev = CGEventCreateScrollWheelEvent(
            None, kCGScrollEventUnitPixel, 1, chunk
        )
        # move cursor position so the event targets the right window
        move = CGEventCreateMouseEvent(
            None, Quartz.kCGEventMouseMoved, (x, y), Quartz.kCGMouseButtonLeft
        )
        CGEventPost(kCGHIDEventTap, move)
        CGEventPost(kCGHIDEventTap, ev)
        if pause:
            time.sleep(pause)


def click_at(x, y):
    down = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventLeftMouseDown, (x, y), Quartz.kCGMouseButtonLeft
    )
    up = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventLeftMouseUp, (x, y), Quartz.kCGMouseButtonLeft
    )
    CGEventPost(kCGHIDEventTap, down)
    time.sleep(0.05)
    CGEventPost(kCGHIDEventTap, up)