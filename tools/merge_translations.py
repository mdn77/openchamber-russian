#!/usr/bin/env python3
"""Merge manual/auto translation JSON files into the TypeScript dictionaries.

RU: сливает JSON-словари в ru.ts / ru.settings.ts, не перезаписывая существующие ключи.
    При наличии translations/live_keys.json удаляет ключи, которых больше нет
    в актуальной сборке OpenChamber.
EN: merges JSON dictionaries into ru.ts / ru.settings.ts without overwriting existing keys.
    When translations/live_keys.json exists, drops keys that no longer exist in
    the current OpenChamber build.
No secrets, no network, no third-party packages.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESSAGES = os.path.join(ROOT, "i18n", "messages")
TRANSLATIONS = os.path.join(ROOT, "translations")
LIVE_KEYS = os.path.join(TRANSLATIONS, "live_keys.json")

KEY_RE = re.compile(r'["\']([A-Za-z0-9_.\-/]+)["\']\s*:')


def load_translations() -> dict[str, str]:
    merged: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(TRANSLATIONS, "*.json"))):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            continue
        for key, value in data.items():
            if isinstance(value, str):
                merged[key] = value
    return merged


def insert_entries(path: str, entries: dict[str, str]) -> int:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    existing = set(KEY_RE.findall(text))
    to_add = {k: v for k, v in entries.items() if k not in existing}
    if not to_add:
        return 0
    marker = "} as const;"
    pos = text.rfind(marker)
    if pos < 0:
        raise SystemExit(f"Cannot find end of dictionary in {path}")
    lines = [
        f"  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)},"
        for k, v in sorted(to_add.items())
    ]
    text = text[:pos] + "\n".join(lines) + "\n" + text[pos:]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return len(to_add)


def prune_dead_keys(path: str, live: set[str]) -> int:
    """Remove dictionary entries that the current build no longer uses."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()

    removed = 0
    out_lines = []
    for line in text.split("\n"):
        match = re.match(r'\s*["\']([A-Za-z0-9_.\-/]+)["\']\s*:', line)
        if match and match.group(1) not in live:
            removed += 1
            continue
        out_lines.append(line)

    if removed:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(out_lines))
    return removed


def main() -> int:
    merged = load_translations()
    settings = {k: v for k, v in merged.items() if k.startswith("settings.")}
    main_dict = {k: v for k, v in merged.items() if not k.startswith("settings.")}
    a = insert_entries(os.path.join(MESSAGES, "ru.settings.ts"), settings)
    b = insert_entries(os.path.join(MESSAGES, "ru.ts"), main_dict)
    print(f"Added to ru.settings.ts: {a}; to ru.ts: {b}")

    if os.path.exists(LIVE_KEYS):
        with open(LIVE_KEYS, encoding="utf-8") as fh:
            live = set(json.load(fh))
        p1 = prune_dead_keys(os.path.join(MESSAGES, "ru.settings.ts"), live)
        p2 = prune_dead_keys(os.path.join(MESSAGES, "ru.ts"), live)
        print(f"Pruned dead keys: {p1 + p2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
