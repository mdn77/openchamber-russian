#!/usr/bin/env python3
"""Sync dictionaries and installer scripts from the upstream Russian installer.

RU: подтягивает словари и установщик из публичного репозитория kotobarsik,
    меняет адреса загрузки на этот репозиторий. Секреты не используются.
EN: pulls dictionaries and installer scripts from the public upstream repo and
    rewrites download URLs to this repository. No secrets are used.
"""

from __future__ import annotations

import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPSTREAM = "https://raw.githubusercontent.com/kotobarsik/openchamber-ru-installer/main"
OURS = "https://raw.githubusercontent.com/mdn77/openchamber-russian/main"

FILES = [
    "i18n/messages/ru.ts",
    "i18n/messages/ru.settings.ts",
    "install.ps1",
    "uninstall.ps1",
    "install-desktop-ru.ps1",
    "uninstall-desktop-ru.ps1",
    "install-desktop-ru.cmd",
    "uninstall-desktop-ru.cmd",
]


def fetch(path: str) -> tuple[str, bool]:
    req = urllib.request.Request(
        f"{UPSTREAM}/{path}", headers={"User-Agent": "openchamber-russian-sync"}
    )
    raw = urllib.request.urlopen(req, timeout=60).read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig" if bom else "utf-8")
    return text.replace(
        "kotobarsik/openchamber-ru-installer", "mdn77/openchamber-russian"
    ), bom


def main() -> int:
    changed = 0
    for path in FILES:
        text, bom = fetch(path)
        target = os.path.join(ROOT, *path.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        old = None
        if os.path.exists(target):
            with open(target, "rb") as fh:
                old = fh.read()
        enc = "utf-8-sig" if bom else "utf-8"
        new = text.encode(enc)
        if old != new:
            with open(target, "wb") as fh:
                fh.write(new)
            print(f"updated: {path}")
            changed += 1
        else:
            print(f"unchanged: {path}")
    print(f"Changed files: {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
