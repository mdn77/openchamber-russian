# OpenChamber — русский перевод / Russian translation

[English below](#english)

![OpenChamber 2.9.2-canary](https://img.shields.io/badge/OpenChamber-2.9.2--canary-blue)
![RU coverage](https://img.shields.io/badge/RU-100%25-success)
![Keys](https://img.shields.io/badge/keys-12%20321-blue)
![No personal secrets](https://img.shields.io/badge/secrets-none-green)

## Русский

Самостоятельный репозиторий с русским переводом OpenChamber Desktop. Перевод не слетает
после обновлений и **не требует личных ключей или секретов**: автоматика использует только
встроенный `GITHUB_TOKEN` GitHub Actions, а новые строки берёт из официальных релизов
OpenChamber.

### Что меняет патч

![До и после: английский интерфейс → русский](docs/comparison.png)

### Как сторож сохраняет перевод

![Схема работы guard после обновления](docs/guard-flow.png)

### Почему перевод пропадал

Перевод не встроен в OpenChamber. Установщик патчит файлы в
`%LOCALAPPDATA%\Programs\@openchamberelectron\resources\web-dist\assets`, создавая чанк
`ru-<hash>.js` и штамп `.ru-patch.json`. Автообновление перезаписывает `assets` — патч исчезает.

Решение: локальный сторож из папки [`guard/`](guard/) проверяет штамп каждые 15 минут и
при логине, а после обновления заново скачивает перевод **из этого репозитория** и накладывает его.

### Установка

Без токенов и секретов:

```powershell
irm https://raw.githubusercontent.com/mdn77/openchamber-russian/main/install.ps1 | iex
```

Потом перезапустите OpenChamber и один раз выберите
**Settings → Appearance → Language → Russian**.

Удаление:

```powershell
irm https://raw.githubusercontent.com/mdn77/openchamber-russian/main/uninstall.ps1 | iex
```

### Автоматическая защита от обновлений

```powershell
# из папки guard/
powershell -ExecutionPolicy Bypass -File setup-task.ps1
powershell -ExecutionPolicy Bypass -File guard.ps1 -CheckOnly -NoWait
```

Сторож не закрывает приложение насильно: если OpenChamber запущен, он дождётся выхода
и починит перевод сразу после закрытия. `repair.cmd` делает принудительный ремонт сейчас.

### Что автоматизировано

- `.github/workflows/auto-translate.yml` каждые 6 часов:
  1. сливает проверенные ручные переводы из `translations/*.json`;
  2. скачивает последний **canary-релиз OpenChamber** с официальной страницы
     `openchamber/openchamber/releases/tag/canary` и находит новые английские ключи;
  3. переводит их по памяти существующих переводов, а при отсутствии — через публичный
     MyMemory API (без ключа), пишет результат в `translations/auto.json`;
  4. коммитит изменения в `main`.

Строки из `translations/auto.json` — машинные, их стоит проверить владельцу.
Ручные переводы лежат в `translations/2.9.1-extra.json`, `translations/2.9.2-canary*.json`.

Репозиторий полностью самостоятелен: он не синхронизируется с чужими словарями и не
отправляет запросов в сторонние переводческие репозитории.

### Точность версии 2.9.1

Для OpenChamber **2.9.1** проверены все ключи из веб-сборки `openchamber-web-2.9.1.tgz`:
добавлены **73 новых ключа** (диалог обмена ссылками, уведомления, аккаунты провайдеров,
настройки визуала, статистика использования). Файл: `translations/2.9.1-extra.json`.

### OpenChamber 2.9.2-canary

Для сборки **2.9.2-canary.20261210.53** добавлены все 849 новых ключей: 723 переведены
через публичный MyMemory API и память переводов (`translations/2.9.2-canary.json`),
126 ключей кластера учётной записи и синхронизации переведены вручную
(`translations/2.9.2-canary-manual.json`). Также исправлены 119 английских строк.
Покрытие словарей сборки — **100 %** (12 321 ключ).

### Файлы

| Путь | Что |
|---|---|
| `i18n/messages/ru.ts` | основной словарь / main dictionary |
| `i18n/messages/ru.settings.ts` | словарь настроек / settings dictionary |
| `docs/*.png` | скриншоты-иллюстрации / illustration images |
| `translations/2.9.1-extra.json` | ручные переводы 2.9.1 / manual 2.9.1 translations |
| `translations/2.9.2-canary.json` | переводы 2.9.2-canary / 2.9.2-canary translations |
| `translations/2.9.2-canary-manual.json` | ручные переводы аккаунта и синхронизации / manual account & sync translations |
| `translations/auto.json` | машинные переводы (на проверку) / auto translations to review |
| `tools/auto_translate.py` | поиск и перевод новых ключей / find + translate new keys |
| `tools/merge_translations.py` | слияние JSON в TS / merge JSON into TS |
| `guard/` | локальная защита от обновлений / local update guard |
| `install*.ps1`, `uninstall*.ps1`, `*.cmd` | установщик / installer |

Источник новых ключей: официальные релизы [openchamber/openchamber](https://github.com/openchamber/openchamber/releases/tag/canary).

---

## English

A self-contained repository with a Russian translation for OpenChamber Desktop. It keeps the
translation after app updates and needs **no personal API keys or secrets** — GitHub Actions
uses only its built-in `GITHUB_TOKEN`, and new strings are taken from official OpenChamber
releases.

### What the patch changes

![Before and after: English UI → Russian UI](docs/comparison.png)

### How the guard protects the translation

![Guard flow after an update](docs/guard-flow.png)

### Why the translation disappeared

The translation is not built into OpenChamber. The installer patches files under
`%LOCALAPPDATA%\Programs\@openchamberelectron\resources\web-dist\assets`, creating a
`ru-<hash>.js` chunk and a `.ru-patch.json` stamp. An auto-update rewrites `assets` and
the patch is gone.

The local guard in [`guard/`](guard/) checks the stamp every 15 minutes and at logon,
then downloads the translation **from this repository** and re-applies it after an update.

### Install

No tokens, no secrets:

```powershell
irm https://raw.githubusercontent.com/mdn77/openchamber-russian/main/install.ps1 | iex
```

Then restart OpenChamber and choose **Settings → Appearance → Language → Russian** once.

Uninstall:

```powershell
irm https://raw.githubusercontent.com/mdn77/openchamber-russian/main/uninstall.ps1 | iex
```

### Automatic update protection

```powershell
# from the guard/ folder
powershell -ExecutionPolicy Bypass -File setup-task.ps1
powershell -ExecutionPolicy Bypass -File guard.ps1 -CheckOnly -NoWait
```

The guard never kills a running app: if OpenChamber is open, it waits for exit and repairs
the translation right after closing. `repair.cmd` forces a repair immediately.

### Automation

- `.github/workflows/auto-translate.yml` runs every 6 hours:
  1. merges reviewed translations from `translations/*.json`;
  2. downloads the latest **canary OpenChamber** release from the official
     `openchamber/openchamber/releases/tag/canary` page and finds new English keys;
  3. translates them from the existing translation memory, else via the public MyMemory API
     (no key), writing to `translations/auto.json`;
  4. commits the result to `main`.

Strings in `translations/auto.json` are machine-generated and should be reviewed by the
owner. Manual translations live in `translations/2.9.1-extra.json` and
`translations/2.9.2-canary*.json`.

The repository is fully self-contained: it does not sync from third-party dictionaries and
makes no requests to other translation repositories.

### 2.9.1 accuracy

For OpenChamber **2.9.1** every key from `openchamber-web-2.9.1.tgz` was checked:
**73 new keys** were added (shared-link dialogs, notifications, provider accounts,
visual settings, usage stats) in `translations/2.9.1-extra.json`.

### OpenChamber 2.9.2-canary

Build **2.9.2-canary.20261210.53** adds 849 new keys: 723 translated via the public
MyMemory API and translation memory (`translations/2.9.2-canary.json`), plus 126 account
and sync keys translated manually (`translations/2.9.2-canary-manual.json`). Another 119
inherited English strings were fixed. Dictionary coverage of the build is **100 %**
(12 321 keys).

### Files

| Path | What |
|---|---|
| `i18n/messages/ru.ts` | main dictionary |
| `i18n/messages/ru.settings.ts` | settings dictionary |
| `docs/*.png` | illustration images |
| `translations/2.9.1-extra.json` | manual 2.9.1 translations |
| `translations/2.9.2-canary.json` | 2.9.2-canary translations |
| `translations/2.9.2-canary-manual.json` | manual account & sync translations |
| `translations/auto.json` | machine translations to review |
| `tools/auto_translate.py` | find + translate new keys |
| `tools/merge_translations.py` | merge JSON into TS dictionaries |
| `guard/` | local update guard |
| `install*.ps1`, `uninstall*.ps1`, `*.cmd` | installer |

Source of new keys: official [openchamber/openchamber](https://github.com/openchamber/openchamber/releases/tag/canary) releases.
