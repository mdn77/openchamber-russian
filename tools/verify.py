#!/usr/bin/env python3
"""Verify the Russian dictionary against the current OpenChamber build.

Checks, using translations/live_keys.json (written by auto_translate.py):
  1. every live key has a Russian translation;
  2. no dictionary entry survives for a key the build dropped;
  3. every interpolation token ({name}) from the English string is preserved.

RU: проверяет словарь русского перевода против актуальной сборки OpenChamber.
EN: checks the Russian dictionary against the current OpenChamber build.
No secrets, no network.
"""

from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESSAGES = os.path.join(ROOT, "i18n", "messages")
TRANSLATIONS = os.path.join(ROOT, "translations")
LIVE_KEYS = os.path.join(TRANSLATIONS, "live_keys.json")
LIVE_VALUES = os.path.join(TRANSLATIONS, "live_values.json")

PAIR_RE = re.compile(r'"([A-Za-z0-9_.\-/]+)"\s*:\s*"((?:[^"\\]|\\.)*)"')
PH_RE = re.compile(r"(\{[A-Za-z0-9_.\-]+\})")


def read_ru() -> dict[str, str]:
    result: dict[str, str] = {}
    for name in ("ru.ts", "ru.settings.ts"):
        path = os.path.join(MESSAGES, name)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for key, value in PAIR_RE.findall(text):
            result[key] = value
    return result


def main() -> int:
    if not os.path.exists(LIVE_KEYS):
        print("No live_keys.json / Нет live_keys.json — skipping / пропуск")
        return 0

    with open(LIVE_KEYS, encoding="utf-8") as fh:
        live = set(json.load(fh))

    ru = read_ru()

    missing = sorted(k for k in live if k not in ru)
    obsolete = sorted(k for k in ru if k not in live)

    print(f"Live keys    : {len(live)}")
    print(f"RU keys      : {len(ru)}")
    print(f"Missing      : {len(missing)}")
    print(f"Obsolete     : {len(obsolete)}")

    broken: list[str] = []
    if os.path.exists(LIVE_VALUES):
        with open(LIVE_VALUES, encoding="utf-8") as fh:
            en_tokens = json.load(fh)
        for key in live:
            ru_value = ru.get(key)
            en_ph = en_tokens.get(key)
            if ru_value is None or en_ph is None:
                continue
            ru_ph = sorted(set(PH_RE.findall(ru_value)))
            if sorted(en_ph) != ru_ph:
                broken.append(
                    f"{key}: missing={sorted(set(en_ph) - set(ru_ph))} "
                    f"extra={sorted(set(ru_ph) - set(en_ph))}"
                )
    print(f"Placeholder mismatches: {len(broken)}")
    for line in broken:
        print(f"  {line}")

    if missing:
        print("Missing keys / Отсутствующие ключи:")
        for key in missing[:50]:
            print(f"  {key}")
    if obsolete:
        print("Obsolete keys / Устаревшие ключи:")
        for key in obsolete[:50]:
            print(f"  {key}")

    if missing or broken:
        return 1
    print("OK / Готово")
    return 0


if __name__ == "__main__":
    sys.exit(main())
