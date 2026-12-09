#!/usr/bin/env python3
"""Find new keys in the latest OpenChamber release and translate them.

RU: находит новые ключи в последнем релизе OpenChamber, переводит их по памяти
    существующих переводов, а при отсутствии — через публичный MyMemory API.
    Никаких ключей и секретов не требуется; автоматические строки помечаются
    в translations/auto.json и должны быть проверены владельцем.
EN: finds new keys in the latest OpenChamber release, reuses existing translations
    by English text and falls back to the public MyMemory API. No keys or secrets.
    Automatic strings are written to translations/auto.json for review.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESSAGES = os.path.join(ROOT, "i18n", "messages")
AUTO_FILE = os.path.join(ROOT, "translations", "auto.json")
PAIR_RE = re.compile(r'"([A-Za-z0-9_.\-/]+)"\s*:\s*"((?:[^"\\]|\\.)*)"')
PH_RE = re.compile(r"(\{[A-Za-z0-9_.\-]+\})")


def api_get(url: str) -> bytes:
    token = os.environ.get("GITHUB_TOKEN", "")
    headers = {"User-Agent": "openchamber-russian"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.urlopen(
        urllib.request.Request(url, headers=headers), timeout=60
    ).read()


def latest_release() -> tuple[str, str]:
    releases = json.loads(
        api_get(
            "https://api.github.com/repos/openchamber/openchamber/releases?per_page=10"
        )
    )
    for release in releases:
        tag = release["tag_name"]
        version = tag.lstrip("v")
        for asset in release.get("assets", []):
            if asset["name"] == f"openchamber-web-{version}.tgz":
                url = asset["browser_download_url"]
                if os.environ.get("GITHUB_TOKEN", ""):
                    url = asset["url"]
                return tag, url
    raise SystemExit("No release with a web tarball found")


def english_keys_from_tgz(url: str) -> dict[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        tgz = os.path.join(tmp, "web.tgz")
        req = urllib.request.Request(url, headers={"User-Agent": "openchamber-russian"})
        if os.environ.get("GITHUB_TOKEN"):
            req.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
            req.add_header("Accept", "application/octet-stream")
        with urllib.request.urlopen(req, timeout=180) as r, open(tgz, "wb") as fh:
            fh.write(r.read())
        result: dict[str, str] = {}
        with tarfile.open(tgz, "r:gz") as tar:
            for member in tar.getmembers():
                if not member.isfile() or not member.name.endswith(".js"):
                    continue
                if "/dist/assets/" not in member.name:
                    continue
                fh = tar.extractfile(member)
                if fh is None:
                    continue
                text = fh.read().decode("utf-8", errors="ignore")
                if 'tr:"common.language.turkish"' not in text:
                    continue
                for key, value in PAIR_RE.findall(text):
                    if "." in key and key != "...":
                        result[key] = value
                break
        if not result:
            raise SystemExit("English dictionary not found in web tarball")
        return result


def read_ru() -> dict[str, str]:
    result: dict[str, str] = {}
    for name in ("ru.ts", "ru.settings.ts"):
        path = os.path.join(MESSAGES, name)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for key, value in PAIR_RE.findall(text):
            result[key] = value
    return result


def unescape(s: str) -> str:
    return (
        s.replace('\\"', '"')
        .replace("\\n", "\n")
        .replace("\\r", "\r")
        .replace("\\t", "\t")
        .replace("\\\\", "\\")
    )


def protect_placeholders(text: str) -> tuple[str, list[str]]:
    found: list[str] = []

    def repl(m: re.Match) -> str:
        found.append(m.group(1))
        return f"ZZPH{len(found) - 1}ZZ"

    return PH_RE.sub(repl, text), found


def restore_placeholders(text: str, placeholders: list[str]) -> str:
    for i, ph in enumerate(placeholders):
        text = text.replace(f"ZZPH{i}ZZ", ph)
    return text


def translate(text: str) -> str | None:
    if not text.strip() or PH_RE.sub("", text).strip() == "":
        return text
    protected, placeholders = protect_placeholders(text)
    encoded = urllib.parse.urlencode({"q": protected, "langpair": "en|ru"})
    try:
        raw = api_get(f"https://api.mymemory.translated.net/get?{encoded}")
        data = json.loads(raw)
        out = data.get("responseData", {}).get("translatedText", "")
        score = float(
            data.get("responseDetails", {}).get("matches", [{}])[0].get("quality", 0)
            or 0
        )
        if not out or "MYMEMORY WARNING" in out.upper():
            return None
        if score and score < 50:
            return None
        return restore_placeholders(out, placeholders)
    except Exception as exc:
        print(f"  translation failed: {exc}", file=sys.stderr)
        return None


def main() -> int:
    tag, url = latest_release()
    print(f"Latest OpenChamber release: {tag}")
    en = english_keys_from_tgz(url)
    print(f"English keys: {len(en)}")
    ru = read_ru()
    missing = {k: v for k, v in en.items() if k not in ru}
    print(f"Missing in RU: {len(missing)}")
    if not missing:
        old = {}
        if os.path.exists(AUTO_FILE):
            with open(AUTO_FILE, encoding="utf-8") as fh:
                old = json.load(fh)
        if old:
            with open(AUTO_FILE, "w", encoding="utf-8") as fh:
                json.dump({}, fh, ensure_ascii=False, indent=2)
            print("All keys covered; cleared auto.json")
        return 0

    # Translation memory: same English text -> already approved Russian text.
    memory: dict[str, str] = {}
    for key, ru_value in ru.items():
        en_value = unescape(en.get(key, ""))
        if en_value and en_value not in memory:
            memory[en_value] = ru_value

    auto: dict[str, str] = {}
    for key, raw_value in sorted(missing.items()):
        en_value = unescape(raw_value)
        if en_value in memory:
            auto[key] = memory[en_value]
            print(f"  [memory] {key}")
            continue
        translated = translate(en_value)
        if translated:
            auto[key] = translated
            print(f"  [api]    {key}")
        else:
            print(f"  [SKIP]   {key}")

    with open(AUTO_FILE, "w", encoding="utf-8") as fh:
        json.dump(auto, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(f"Auto-translated: {len(auto)}/{len(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
