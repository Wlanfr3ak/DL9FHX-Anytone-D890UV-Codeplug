#!/usr/bin/env python3
"""cps_auto.py – AnyTone CPS D890UV fernsteuern (VB6, Win32).

Die CPS ist ein 32-Bit-VB6-Programm; UI-Automation (UIA) ist unzuverlaessig,
aber Menues sind echte HMENUs -> WM_COMMAND per PostMessage ist stabil.
Dateidialoge sind Standard-#32770-CommonDialogs (Edit + Buttons).
VB6-MsgBoxen sind #32770-Dialoge mit Static-Text + OK/Abbrechen/Ja/Nein.

Menue-IDs (enumeriert aus HMENU):
  File:    New=2  Open=3  Save=4  SaveAs=5  Exit=9
  Program: Read=31  Write=32
  Tool:    Import=38  Export=39

Aufruf (CLI):
  python tools/cps_auto.py open <pfad.rdt>
  python tools/cps_auto.py import <pfad.csv> [pfad.csv ...]
  python tools/cps_auto.py save
  python tools/cps_auto.py saveas <pfad.rdt>
  python tools/cps_auto.py write          # Write To Radio
  python tools/cps_auto.py status         # Fenster/Dialoge zeigen
"""
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

U = ctypes.windll.user32
WM_COMMAND = 0x111
BM_CLICK = 0x00F5

CPS_EXE = r"C:\Program Files (x86)\D890UV_1.04\D890UV.exe"

M_NEW, M_OPEN, M_SAVE, M_SAVEAS, M_EXIT = 2, 3, 4, 5, 9
M_READ, M_WRITE = 31, 32
M_IMPORT, M_EXPORT = 38, 39

EnumChildProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _children(hwnd):
    out = []

    def cb(h, lp):
        buf = ctypes.create_unicode_buffer(512)
        U.GetWindowTextW(h, buf, 512)
        cls = ctypes.create_unicode_buffer(64)
        U.GetClassNameW(h, cls, 64)
        out.append({"h": h, "cls": cls.value, "text": buf.value,
                    "vis": bool(U.IsWindowVisible(h))})
        return True

    U.EnumChildWindows(hwnd, EnumChildProc(cb), 0)
    return out


def _top_windows(pid):
    out = []

    def cb(h, lp):
        p = wintypes.DWORD()
        U.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            buf = ctypes.create_unicode_buffer(512)
            U.GetWindowTextW(h, buf, 512)
            cls = ctypes.create_unicode_buffer(64)
            U.GetClassNameW(h, cls, 64)
            out.append({"h": h, "cls": cls.value, "text": buf.value,
                        "vis": bool(U.IsWindowVisible(h))})
        return True

    U.EnumWindows(EnumChildProc(cb), 0)
    return out


def cps_hwnds(pid=None):
    """(main_hwnd, pid) der CPS finden; optional CPS starten."""
    if pid is None:
        try:
            import pywinauto
            app = pywinauto.Application(backend="win32").connect(
                path=CPS_EXE, timeout=5)
            pid = app.process
        except Exception:
            subprocess.Popen([CPS_EXE])
            time.sleep(4)
            import pywinauto
            app = pywinauto.Application(backend="win32").connect(
                path=CPS_EXE, timeout=15)
            pid = app.process
    for w in _top_windows(pid):
        if w["cls"] == "ThunderRT6FormDC":
            return w["h"], pid
    raise RuntimeError("CPS-Hauptfenster nicht gefunden")


def cmd(hwnd, mid):
    U.PostMessageW(hwnd, WM_COMMAND, mid, 0)


def dialogs(pid):
    return [w for w in _top_windows(pid) if w["cls"] == "#32770"
            and w["vis"]]


def dialog_text(dh):
    return [c["text"] for c in _children(dh) if c["cls"] == "Static"]


def dialog_buttons(dh):
    return [(c["h"], c["text"]) for c in _children(dh)
            if c["cls"] == "Button" and c["vis"]]


def click_button(dh, label):
    for h, t in dialog_buttons(dh):
        if t.strip("&") == label or t == label:
            if U.IsWindow(h):
                U.PostMessageW(h, BM_CLICK, 0, 0)
                return True
    return False


def wait_dialog(pid, timeout=15, text_probe=None):
    t0 = time.time()
    while time.time() - t0 < timeout:
        for d in dialogs(pid):
            if text_probe is None or any(
                    text_probe in s for s in dialog_text(d["h"])):
                return d
        time.sleep(0.4)
    return None


def dismiss_info(pid, probe="increased items", button="OK", timeout=10):
    """Den bekannten CSV-Import-Hinweisdialog wegklicken."""
    d = wait_dialog(pid, timeout, probe)
    if d:
        print(f"  Hinweisdialog: {dialog_text(d['h'])[0][:80]}")
        click_button(d["h"], button)
        time.sleep(0.5)
        return True
    return False


def wait_closed(hwnd, timeout=15):
    """Warten bis ein Fenster nicht mehr existiert."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not U.IsWindow(hwnd):
            return True
        time.sleep(0.3)
    return False


def _dlg_accept_button(dh):
    """Den OK/Oeffnen/Speichern-Button (CtrlID 1) eines #32770-Dialogs."""
    for c in _children(dh):
        if c["cls"] == "Button" and U.GetDlgCtrlID(c["h"]) == 1:
            return c["h"]
    return None


def file_pick(pid, path, timeout=15):
    """Standard-Dateidialog (#32770, Vista+ Common Item Dialog).

    WICHTIG: WM_COMMAND/BM_CLICK/SetWindowText/mouse_event werden von
    diesem Dialog komplett ignoriert (Messages laufen durch, aber der
    OK-Pfad feuert nicht). Was funktioniert: echte Tastatureingabe via
    SendInput -> pywinauto type_keys ins Edit + {ENTER}.
    """
    from pywinauto import Application
    t0 = time.time()
    dlg = None
    while time.time() - t0 < timeout:
        for d in dialogs(pid):
            edits = [c for c in _children(d["h"])
                     if c["cls"] == "Edit" and c["vis"]]
            if edits:
                dlg = d["h"]
                break
        if dlg:
            break
        time.sleep(0.4)
    if not dlg:
        return False

    U.SetForegroundWindow(dlg)
    time.sleep(0.4)
    app = Application(backend="win32").connect(handle=dlg)
    w = app.window(handle=dlg)
    edit = w.child_window(class_name="Edit")
    edit.click_input()
    time.sleep(0.3)
    edit.type_keys("^a{BACKSPACE}", set_foreground=False)
    edit.type_keys(path, with_spaces=True, set_foreground=False)
    time.sleep(0.4)
    edit.type_keys("{ENTER}", set_foreground=False)
    return wait_closed(dlg, timeout)


def status(pid):
    for w in _top_windows(pid):
        if not w["vis"]:
            continue
        print(f"  [{w['cls']}] {w['text'][:80]!r}")
        if w["cls"] == "#32770":
            for s in dialog_text(w["h"]):
                print(f"      static: {s[:100]!r}")
            print(f"      buttons: {[t for _, t in dialog_buttons(w['h'])]}")


def main():
    op = sys.argv[1] if len(sys.argv) > 1 else "status"
    hwnd, pid = cps_hwnds()
    print(f"CPS pid={pid} hwnd={hex(hwnd)}")

    if op == "open":
        cmd(hwnd, M_OPEN)
        dismiss_info(pid)
        if file_pick(pid, sys.argv[2]):
            print("geoeffnet:", sys.argv[2])
        else:
            print("FEHLER: Dateidialog nicht bedienbar")
    elif op == "import":
        cmd(hwnd, M_IMPORT)
        dismiss_info(pid)
        for path in sys.argv[2:]:
            if file_pick(pid, path):
                print("importiert:", path)
            else:
                print("FEHLER Import:", path)
            dismiss_info(pid, timeout=3)
    elif op == "save":
        cmd(hwnd, M_SAVE)
        wait_dialog(pid, 5)
    elif op == "saveas":
        cmd(hwnd, M_SAVEAS)
        if file_pick(pid, sys.argv[2]):
            print("gespeichert:", sys.argv[2])
    elif op == "write":
        cmd(hwnd, M_WRITE)
        time.sleep(1)
        status(pid)
    elif op == "status":
        status(pid)


if __name__ == "__main__":
    main()
