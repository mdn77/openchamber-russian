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
# Newer builds emit dictionaries with backtick-quoted values: "key":`value`
BACKTICK_PAIR_RE = re.compile(r'"([A-Za-z0-9_.\-/]+)"\s*:\s*`((?:[^`\\]|\\.)*)`')
PH_RE = re.compile(r"(\{[A-Za-z0-9_.\-]+\})")
LOCALE_MARKER = b"common.language.turkish"
ENGLISH_MARKER = b'"common.loading":`Loading...`'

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


def download(url: str, dest: str, asset: dict | None = None) -> None:
    # ponytail: public release assets work without a token; API asset URLs with
    # GITHUB_TOKEN return JSON metadata (401/JSON body) on large release assets.
    req = urllib.request.Request(url, headers={"User-Agent": "openchamber-russian"})
    with urllib.request.urlopen(req, timeout=900) as r, open(dest, "wb") as fh:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)
    if asset is not None and os.path.getsize(dest) != asset.get("size"):
        raise RuntimeError(
            f"Incomplete download of {asset['name']}: "
            f"{os.path.getsize(dest)} != {asset.get('size')}"
        )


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
    return asset["browser_download_url"]


def dictionary_from_text(text: str) -> dict[str, str]:
    """Extract key/value pairs from either quoted or backtick dictionaries."""
    pairs = BACKTICK_PAIR_RE.findall(text)
    if len(pairs) < 100:
        pairs = PAIR_RE.findall(text)
    return {key: value for key, value in pairs if "." in key and key != "..."}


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
        download(url, zp, asset)

        # Prefer the English chunk; locale chunks would give a translated dictionary.
        english_name = None
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                if name.endswith(".js") and ENGLISH_MARKER in z.read(name):
                    english_name = name
                    break
            if english_name is None:
                for name in z.namelist():
                    if not name.endswith(".js"):
                        continue
                    try:
                        data = z.read(name)
                    except Exception:
                        continue
                    if LOCALE_MARKER in data:
                        english_name = name
                        break
            if english_name is None:
                raise SystemExit("English dictionary not found in the canary zip")

            data = z.read(english_name)
            keys = dictionary_from_text(data.decode("utf-8", errors="ignore"))
            if not keys:
                raise SystemExit("English dictionary not found in the canary zip")
            print(f"Dictionary found in {english_name}")
            return asset["name"], keys


def english_keys_from_tgz(url: str, asset: dict | None = None) -> dict[str, str]:
    """Read the English dictionary from a stable release web tarball."""
    with tempfile.TemporaryDirectory() as tmp:
        tgz = os.path.join(tmp, "web.tgz")
        download(url, tgz, asset)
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
                if ENGLISH_MARKER.decode() not in text:
                    continue
                result = dictionary_from_text(text)
                if result:
                    print(f"Dictionary found in {member.name}")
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
                return release["tag_name"], asset_url(asset), asset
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
        if not isinstance(data, dict):
            return None
        response_data = data.get("responseData")
        if isinstance(response_data, str):
            return None
        out = (
            response_data.get("translatedText", "")
            if isinstance(response_data, dict)
            else ""
        )
        details = data.get("responseDetails")
        matches = details.get("matches", [{}]) if isinstance(details, dict) else [{}]
        score = float(matches[0].get("quality", 0) or 0) if matches else 0
        if not out or "MYMEMORY WARNING" in out.upper():
            return None
        if score and score < 50:
            return None
        return restore_placeholders(out, placeholders)
    except Exception as exc:
        print(f"  translation failed: {exc}", file=sys.stderr)
        return None


def translate_local_batch(items: dict[str, str]) -> dict[str, str]:
    """Fallback: free local Ollama model, preserving placeholders/technical terms."""
    import time

    model = os.environ.get("OC_LOCAL_MODEL", "qwen3.5:9b-text")
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    rules = (
        "Translate these software UI strings from English to Russian for OpenChamber Desktop. "
        "Return ONLY a JSON object mapping each exact key to its Russian translation. "
        "Keep {placeholders}, %s/%d, <tags>, HTML entities and \\n unchanged; keep technical "
        "names (OpenChamber, MCP, API, Git, PR, WebCodecs, MB, URL, JSON) in Latin.\n\n"
    )
    pairs = list(items.items())
    out: dict[str, str] = {}
    # ponytail: 40 chunks (~480 keys) cap so an unreachable Ollama cannot stall a run.
    for i in range(0, min(len(pairs), 480), 12):
        batch = dict(pairs[i : i + 12])
        body = json.dumps(
            {
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": rules + json.dumps(batch, ensure_ascii=False),
                    }
                ],
                "stream": False,
                "think": False,
                "options": {"temperature": 0.1},
            }
        ).encode()
        try:
            raw = urllib.request.urlopen(
                urllib.request.Request(
                    f"{host}/api/chat",
                    data=body,
                    headers={"Content-Type": "application/json"},
                ),
                timeout=300,
            ).read()
            txt = json.loads(raw)["message"]["content"].strip()
            m = re.search(r"\{.*\}", txt, re.S)
            if m:
                parsed = json.loads(m.group(0))
                out.update(
                    {
                        k: parsed[k]
                        for k in batch
                        if isinstance(parsed.get(k), str) and parsed[k].strip()
                    }
                )
        except Exception as exc:
            print(f"  local translation failed: {exc}", file=sys.stderr)
            time.sleep(2)
    return out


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
        tag, url, asset = newest_stable_release()
        print(f"Source: stable release {tag}")
        en = english_keys_from_tgz(url, asset)
    else:
        try:
            name, en = english_keys_from_canary_zip()
            print(f"Source: canary asset {name}")
        except (SystemExit, RuntimeError, zipfile.BadZipFile) as exc:
            print(
                f"Canary source unavailable ({exc}); falling back to stable",
                file=sys.stderr,
            )
            tag, url, asset = newest_stable_release()
            print(f"Source: stable release {tag}")
            en = english_keys_from_tgz(url, asset)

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
    to_translate: dict[str, str] = {}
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
            to_translate[key] = en_value
            print(f"  [local]  {key}")
    if to_translate:
        auto.update(translate_local_batch(to_translate))

    with open(AUTO_FILE, "w", encoding="utf-8") as fh:
        json.dump(auto, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(f"Auto-translated: {len(auto)}/{len(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
