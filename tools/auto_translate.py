#!/usr/bin/env python3
"""Find new keys in the latest OpenChamber release and translate them.

Source of truth: the canary release's macOS zip, which ships the raw web
assets. The canary release has no web tarball (only installers), and the
installer payloads are compressed, so the zip is the only place the live
English dictionary can be read from without installing anything.

RU: находит новые ключи в актуальном релизе OpenChamber, переводит их по памяти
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
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESSAGES = os.path.join(ROOT, "i18n", "messages")
AUTO_FILE = os.path.join(ROOT, "translations", "auto.json")
LIVE_KEYS_FILE = os.path.join(ROOT, "translations", "live_keys.json")
LIVE_VALUES_FILE = os.path.join(ROOT, "translations", "live_values.json")
PAIR_RE = re.compile(r'"([A-Za-z0-9_.\-/]+)"\s*:\s*"((?:[^"\\]|\\.)*)"')
PH_RE = re.compile(r"(\{[A-Za-z0-9_.\-]+\})")
LOCALE_MARKER = b'tr:"common.language.turkish"'

CANARY_TAG = "canary"
REPO = "openchamber/openchamber"


def api_get(url: str, accept: str | None = None) -> bytes:
    token = os.environ.get("GITHUB_TOKEN", "")
    headers = {"User-Agent": "openchamber-russian"}
    if accept:
        headers["Accept"] = accept
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.urlopen(
        urllib.request.Request(url, headers=headers), timeout=60
    ).read()


def download(url: str, dest: str) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "openchamber-russian"})
    token = os.environ.get("GITHUB_TOKEN", "")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=900) as r, open(dest, "wb") as fh:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)


def release_by_tag(tag: str) -> dict:
    return json.loads(
        api_get(f"https://api.github.com/repos/{REPO}/releases/tags/{tag}")
    )


def pick_asset(release: dict, predicate) -> dict | None:
    for asset in release.get("assets", []):
        if predicate(asset["name"]):
            return asset
    return None


def asset_url(asset: dict) -> str:
    if os.environ.get("GITHUB_TOKEN"):
        return asset["url"]
    return asset["browser_download_url"]


def english_keys_from_canary_zip() -> tuple[str, dict[str, str]]:
    """Read the English dictionary from the canary macOS zip."""
    release = release_by_tag(CANARY_TAG)
    print(f"Canary release: {release['tag_name']}")

    asset = pick_asset(
        release, lambda n: n.endswith("-mac-x64.zip") and "canary" in n
    ) or pick_asset(release, lambda n: n.endswith("-mac-arm64.zip"))
    if not asset:
        raise SystemExit("No macOS zip in the canary release")

    url = asset_url(asset)
    print(f"Downloading asset: {asset['name']} ({asset['size']} bytes)")

    with tempfile.TemporaryDirectory() as tmp:
        zp = os.path.join(tmp, "canary.zip")
        download(url, zp)

        keys: dict[str, str] = {}
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                if not name.endswith(".js"):
                    continue
                try:
                    data = z.read(name)
                except Exception:
                    continue
                if LOCALE_MARKER not in data:
                    continue
                text = data.decode("utf-8", errors="ignore")
                for key, value in PAIR_RE.findall(text):
                    if "." in key and key != "...":
                        keys[key] = value
                if keys:
                    print(f"Dictionary found in {name}")
                    break
        if not keys:
            raise SystemExit("English dictionary not found in the canary zip")
        return asset["name"], keys


def english_keys_from_tgz(url: str) -> dict[str, str]:
    """Read the English dictionary from a stable release web tarball."""
    with tempfile.TemporaryDirectory() as tmp:
        tgz = os.path.join(tmp, "web.tgz")
        download(url, tgz)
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
                if LOCALE_MARKER.decode() not in text:
                    continue
                for key, value in PAIR_RE.findall(text):
                    if "." in key and key != "...":
                        result[key] = value
                break
        if not result:
            raise SystemExit("English dictionary not found in web tarball")
        return result


def newest_stable_release() -> tuple[str, str]:
    """Newest non-draft release that ships a web tarball."""
    releases = json.loads(
        api_get(f"https://api.github.com/repos/{REPO}/releases?per_page=30")
    )
    for release in releases:
        if release.get("draft"):
            continue
        version = release["tag_name"].lstrip("v")
        for asset in release.get("assets", []):
            if asset["name"] == f"openchamber-web-{version}.tgz":
                return release["tag_name"], asset_url(asset)
    raise SystemExit("No stable release with a web tarball found")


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


def check_placeholders(en: dict[str, str], ru: dict[str, str]) -> list[str]:
    """Report translations that dropped or invented an interpolation token."""
    problems: list[str] = []
    for key, en_value in en.items():
        ru_value = ru.get(key)
        if ru_value is None:
            continue
        en_ph = set(PH_RE.findall(en_value))
        ru_ph = set(PH_RE.findall(ru_value))
        if en_ph != ru_ph:
            missing = sorted(en_ph - ru_ph)
            added = sorted(ru_ph - en_ph)
            problems.append(f"{key}: missing={missing} extra={added}")
    return problems


def main() -> int:
    source = os.environ.get("OC_SOURCE", "canary").strip().lower()

    if source == "stable":
        tag, url = newest_stable_release()
        print(f"Source: stable release {tag}")
        en = english_keys_from_tgz(url)
    else:
        try:
            name, en = english_keys_from_canary_zip()
            print(f"Source: canary asset {name}")
        except SystemExit as exc:
            print(
                f"Canary source unavailable ({exc}); falling back to stable",
                file=sys.stderr,
            )
            tag, url = newest_stable_release()
            print(f"Source: stable release {tag}")
            en = english_keys_from_tgz(url)

    print(f"English keys: {len(en)}")

    # Record which keys the current build actually uses, so the merge step can
    # drop entries that an upstream rename made obsolete.
    with open(LIVE_KEYS_FILE, "w", encoding="utf-8") as fh:
        json.dump(sorted(en.keys()), fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    # Keep only the interpolation tokens per key so the verifier can compare
    # placeholders without storing the whole English dictionary. Most strings
    # carry no tokens at all, so those keys are left out entirely.
    tokens = {
        key: sorted(set(PH_RE.findall(value)))
        for key, value in en.items()
        if PH_RE.search(value)
    }
    with open(LIVE_VALUES_FILE, "w", encoding="utf-8") as fh:
        json.dump(tokens, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    ru = read_ru()

    broken = check_placeholders(en, ru)
    if broken:
        print(f"Placeholder mismatches: {len(broken)}")
        for line in broken:
            print(f"  [PH]    {line}")
    else:
        print("Placeholder mismatches: 0")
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
