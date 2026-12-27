#!/usr/bin/env python3
"""Patch an installed OpenChamber Desktop with the Russian translation.

Works with the 2.12.x bundle layout (backtick template literals) and the older
double-quoted layout. No secrets, no network: reads i18n/messages/*.ts from this
repository and writes the patched assets into the installed app.

RU: накладывает русский перевод на установленный OpenChamber Desktop
(поддерживает формат 2.12.x с обратными кавычками и старый формат).
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESSAGES = os.path.join(ROOT, "i18n", "messages")
PAIR_RE = re.compile(r'"([A-Za-z0-9_.\-/]+)"\s*:\s*"((?:[^"\\]|\\.)*)"')


def read_ru(messages_dir: str | None = None) -> dict[str, str]:
    result: dict[str, str] = {}
    base = messages_dir or MESSAGES
    for name in ("ru.ts", "ru.settings.ts"):
        with open(os.path.join(base, name), encoding="utf-8") as fh:
            text = fh.read()
        for key, raw in PAIR_RE.findall(text):
            result[key] = json.loads('"' + raw + '"')
    return result


def short_hash(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:8]


def find_install() -> str:
    p = os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Programs", "@openchamberelectron"
    )
    if os.path.isdir(os.path.join(p, "resources", "web-dist", "assets")):
        return p
    raise SystemExit("OpenChamber installation not found; pass --install <dir>")


def app_version(install: str) -> str:
    exe = os.path.join(install, "OpenChamber.exe")
    if not os.path.exists(exe):
        return "unknown"
    try:
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-Item -LiteralPath '%s').VersionInfo.FileVersion"
                % exe.replace("'", "''"),
            ],
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
            text=True,
            timeout=30,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def backup(path: str) -> None:
    bak = path + ".bak"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)


def find_file(assets: str, *needles: str) -> str | None:
    for path in glob.glob(os.path.join(assets, "*.js")):
        name = os.path.basename(path)
        if re.match(r"^ru-[0-9a-f]{8}\.js$", name):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        if all(n in text for n in needles):
            return path
    return None


def patch_core(text: str, chunk_name: str) -> tuple[str, dict[str, str]]:
    states: dict[str, str] = {}

    # 1. locale array: [`en`,`de`,...] or ["en","de",...]
    m = re.search(r'\[(`en`|"en")(?:,(?:`[A-Za-z-]+`|"[A-Za-z-]+"))+\]', text)
    if not m:
        states["locales"] = "FAILED"
    elif re.search(r'[`"]ru[`"]', m.group(0)):
        states["locales"] = "already"
    else:
        q = "`" if m.group(0).startswith("[`") else '"'
        text = text[: m.end() - 1] + "," + q + "ru" + q + "]" + text[m.end() :]
        states["locales"] = "patched"

    # 2. label map: tr:`common.language.turkish`
    m = re.search(r'tr:(`|")common\.language\.turkish\1', text)
    if not m:
        states["labels"] = "FAILED"
    elif re.search(r'ru:(`|")common\.language\.russian\1', text):
        states["labels"] = "already"
    else:
        q = m.group(1)
        text = (
            text[: m.end()]
            + ",ru:"
            + q
            + "common.language.russian"
            + q
            + text[m.end() :]
        )
        states["labels"] = "patched"

    # 3. English dictionary label
    if re.search(r'"common\.language\.russian":\s*[`"]Russian[`"]', text):
        states["en-label"] = "already"
    else:
        m = re.search(r'"common\.language\.turkish":(`|")Turkish\1,', text)
        if not m:
            m = re.search(r'"common\.language\.hebrew":(`|")Hebrew\1,', text)
        if not m:
            states["en-label"] = "skip"
        else:
            q = m.group(1)
            ins = '"common.language.russian":' + q + "Russian" + q + ","
            text = text[: m.end()] + ins + text[m.end() :]
            states["en-label"] = "patched"

    # 4. normalizeLocale: add ru branch before tr
    if re.search(
        r"===`ru`\|\|[A-Za-z_$][\w$]*\.startsWith\(`ru-`\)", text
    ) or re.search(r'==="ru"\|\|[A-Za-z_$][\w$]*\.startsWith\("ru-"\)', text):
        states["normalize"] = "already"
    else:
        m = re.search(
            r"if\(([A-Za-z_$][\w$]*)===`tr`\|\|\1\.startsWith\(`tr-`\)\)return`tr`;",
            text,
        )
        if m:
            p = m.group(1)
            ins = "if(%s===`ru`||%s.startsWith(`ru-`))return`ru`;" % (p, p)
            text = text[: m.start()] + ins + text[m.start() :]
            states["normalize"] = "patched"
        else:
            m = re.search(
                r'if\(([A-Za-z_$][\w$]*)==="tr"\|\|\1\.startsWith\("tr-"\)\)return"tr";',
                text,
            )
            if not m:
                states["normalize"] = "FAILED"
            else:
                p = m.group(1)
                ins = 'if(%s==="ru"||%s.startsWith("ru-"))return"ru";' % (p, p)
                text = text[: m.start()] + ins + text[m.start() :]
                states["normalize"] = "patched"

    # 5. dynamic import branch before {dict:U}
    if chunk_name in text and re.search(
        r'===`ru`\?await\s+\w+\(\(\)=>import\("\./' + re.escape(chunk_name) + r'"\)',
        text,
    ):
        states["import"] = "already"
    else:
        # remove stale ru branch (old hash or old syntax)
        text = re.sub(
            r':[A-Za-z_$][\w$]*===`ru`\?await\s+\w+\(\(\)=>import\("\./ru-[0-9a-f]{8}\.js"\),\[\]\)',
            "",
            text,
        )
        m = re.search(
            r'([A-Za-z_$][\w$]*)===`(?:gl|tr|pl)`\?await\s+(\w+)\(\(\)=>import\("\./[A-Za-z-]+-[^"]+\.js"\),(\[\]|__vite__mapDeps\(\[[0-9,]*\]\))\)',
            text,
        )
        anchor = text.rfind(":{dict:")
        if m and anchor >= 0:
            param, fn, deps = m.group(1), m.group(2), m.group(3)
            branch = ':%s===`ru`?await %s(()=>import("./%s"),%s)' % (
                param,
                fn,
                chunk_name,
                deps,
            )
            text = text[:anchor] + branch + text[anchor:]
            states["import"] = "patched"
        else:
            states["import"] = "FAILED"

    # 6. startup locale: restoreLocale calls a locale getter -> force `ru`
    if re.search(
        r'restoreLocale:\(\)=>\{[^{}]*?[`"]ru[`"],`startup`|restoreLocale:\(\)=>\{[^{}]*?[`"]ru[`"],"startup"',
        text,
    ):
        states["init"] = "already"
    else:
        m = re.search(
            r'(restoreLocale:\(\)=>\{[^{}]*?\b[A-Za-z_$][\w$]*\()([A-Za-z_$][\w$]*)\(\)(,\s*(?:`|")startup)',
            text,
        )
        if m:
            q = "`" if "`" in m.group(3) else '"'
            repl = m.group(1) + q + "ru" + q + m.group(3)
            text = text[: m.start()] + repl + text[m.end() :]
            states["init"] = "patched"
        else:
            states["init"] = "FAILED"

    # 7. profile locale sync guard
    guard = 'try{if(JSON.parse(window.localStorage.getItem("openchamber.i18n.v1")||"null")?.locale==="ru")return Promise.resolve(true)}catch{}'
    m = re.search(r"applyProfileLocale:[A-Za-z_$][\w$]*=>\{", text)
    if m:
        if text.startswith(guard, m.end()):
            states["profile"] = "already"
        else:
            text = text[: m.end()] + guard + text[m.end() :]
            states["profile"] = "patched"
    else:
        states["profile"] = "skip"

    return text, states


def patch_intl(text: str) -> tuple[str, str]:
    if "ru:`ru-RU`" in text or 'ru:"ru-RU"' in text:
        return text, "already"
    m = re.search(r'\{en:(`|")en-US\1[^{}]{0,500}?\}', text)
    if not m:
        return text, "skip"
    q = m.group(1)
    ins = ",ru:" + q + "ru-RU" + q
    return text[: m.end() - 1] + ins + "}" + text[m.end() :], "patched"


def patch_copy(text: str) -> tuple[str, str]:
    if "ru:()=>Promise.resolve({copy:" in text:
        return text, "already"
    m = re.search(r"\{de:\(\)=>[^{}]*he:\(\)=>[^{}]*\}", text)
    if not m:
        return text, "skip"
    m_en = re.search(r"byLocale:\{en:([A-Za-z_$][\w$]*)\}", text)
    if not m_en:
        return text, "FAILED"
    ins = ",ru:()=>Promise.resolve({copy:%s})" % m_en.group(1)
    at = m.end() - 1
    return text[:at] + ins + text[at:], "patched"


def main() -> int:
    install = find_install()
    if "--install" in sys.argv:
        install = sys.argv[sys.argv.index("--install") + 1]
    assets = os.path.join(install, "resources", "web-dist", "assets")
    if not os.path.isdir(assets):
        raise SystemExit("assets not found: " + assets)
    print("[i] assets:", assets)

    messages_dir = None
    if "--messages" in sys.argv:
        messages_dir = sys.argv[sys.argv.index("--messages") + 1]
    entries = read_ru(messages_dir)
    if len(entries) < 100:
        raise SystemExit("too few keys: %d" % len(entries))
    print("[i] keys:", len(entries))

    keys_sorted = sorted(entries)
    body = ",".join(
        json.dumps(k, ensure_ascii=False)
        + ":"
        + json.dumps(entries[k], ensure_ascii=False)
        for k in keys_sorted
    )
    chunk_content = "const dict={" + body + "};export{dict as dict};"
    chunk_name = "ru-%s.js" % short_hash(chunk_content)
    chunk_path = os.path.join(assets, chunk_name)

    core_path = find_file(
        assets,
        "common.language.turkish",
        "common.language.hebrew",
        "openchamber.i18n.v1",
    )
    if not core_path:
        raise SystemExit("i18n core not found")
    intl_path = find_file(assets, "en-US", "en:`en-US`") or find_file(
        assets, "en-US", 'en:"en-US"'
    )
    if not intl_path:
        intl_path = find_file(assets, "en-US", "ru-RU") or core_path
    tips_path = find_file(assets, "byLocale:{en:", "de:()=>", "he:()=>")
    if tips_path in (core_path, intl_path):
        tips_path = None
    print("[i] core:", os.path.basename(core_path))
    print("[i] intl:", os.path.basename(intl_path))
    print("[i] tips:", os.path.basename(tips_path) if tips_path else None)
    print("[i] chunk:", chunk_name)

    # backup + patch
    targets = (
        [core_path]
        + ([intl_path] if intl_path != core_path else [])
        + ([tips_path] if tips_path else [])
    )
    for p in targets:
        backup(p)

    core = open(core_path, encoding="utf-8").read()
    core, cstates = patch_core(core, chunk_name)
    intl = open(intl_path, encoding="utf-8").read()
    intl, istate = patch_intl(intl)
    tips = open(tips_path, encoding="utf-8").read() if tips_path else None
    if tips_path:
        tips, tstate = patch_copy(tips)
    else:
        tstate = "skip"

    print("[i] states:", cstates, "intl:", istate, "tips:", tstate)
    failed = [k for k, v in cstates.items() if v == "FAILED"]
    if istate == "FAILED" or tstate == "FAILED":
        failed.append("intl/tips")
    if failed:
        raise SystemExit("patch failed: " + ", ".join(failed))

    with open(chunk_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(chunk_content)
    if core != open(core_path, encoding="utf-8").read():
        with open(core_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(core)
    if intl_path != core_path and intl != open(intl_path, encoding="utf-8").read():
        with open(intl_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(intl)
    if tips_path and tips != open(tips_path, encoding="utf-8").read():
        with open(tips_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(tips)

    # drop stale ru chunks
    for old in glob.glob(os.path.join(assets, "ru-*.js")):
        if os.path.basename(old) != chunk_name and re.match(
            r"^ru-[0-9a-f]{8}\.js$", os.path.basename(old)
        ):
            try:
                os.remove(old)
            except OSError:
                pass

    # optional syntax check
    node = shutil.which("node")
    if node:
        for p in [chunk_path, core_path, intl_path] + (
            [tips_path] if tips_path else []
        ):
            r = subprocess.run([node, "--check", p], capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit("node --check failed for %s:\n%s" % (p, r.stderr))
        print("[i] node --check OK")

    ver = app_version(install)
    stamp = {
        "appVersion": ver,
        "chunk": chunk_name,
        "keys": len(entries),
        "dictHash": short_hash("|".join(keys_sorted)),
        "date": __import__("datetime").datetime.now().astimezone().isoformat(),
        "core": os.path.basename(core_path),
        "intl": None if intl_path == core_path else os.path.basename(intl_path),
        "tips": os.path.basename(tips_path) if tips_path else None,
    }
    with open(os.path.join(assets, ".ru-patch.json"), "w", encoding="utf-8") as fh:
        json.dump(stamp, fh, ensure_ascii=False, indent=2)
    print("[+] Russian patch applied:", ver, chunk_name, len(entries), "keys")

    # clear caches (best effort)
    appdata = os.environ.get("APPDATA", "")
    for rel in (
        r"OpenChamber\Service Worker",
        r"OpenChamber\Cache\Cache_Data",
        r"OpenChamber\ScriptCache",
    ):
        d = os.path.join(appdata, rel)
        if os.path.isdir(d):
            for item in glob.glob(os.path.join(d, "*")):
                try:
                    if os.path.isdir(item):
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        os.remove(item)
                except OSError:
                    pass
    print("[+] Done. Restart OpenChamber.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
