# OpenChamber — русский перевод / Russian translation

[English below](#english)

![OpenChamber 2.12.2](https://img.shields.io/badge/OpenChamber-2.12.2-blue)
![RU coverage](https://img.shields.io/badge/RU-100%25-success)
![Keys](https://img.shields.io/badge/keys-11%20544-blue)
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

Сторож также сверяет хеш словаря с репозиторием: если перевод в репозитории изменился,
приложение будет переведено на новую версию словаря при следующем закрытии.

### Что автоматизировано

- `.github/workflows/auto-translate.yml` каждые 6 часов:
  1. сливает проверенные ручные переводы из `translations/*.json`;
  2. скачивает последний **canary-релиз OpenChamber** с официальной страницы
     `openchamber/openchamber/releases/tag/canary` и находит новые английские ключи;
  3. переводит их по памяти существующих переводов, а при отсутствии — через публичный
     MyMemory API (без ключа), пишет результат в `translations/auto.json`;
  4. вычищает ключи, которых больше нет в сборке;
  5. проверяет, что все `{плейсхолдеры}` подстановки сохранились;
  6. коммитит изменения в `main`.

Строки из `translations/auto.json` — машинные, их стоит проверить владельцу.
Ручные переводы лежат в `translations/2.9.1-extra.json`, `translations/2.9.2-canary*.json`.

Репозиторий полностью самостоятелен: он не синхронизируется с чужими словарями и не
отправляет запросов в сторонние переводческие репозитории.

### Где берётся английский словарь

Canary-релиз не содержит веб-тарбола (`openchamber-web-*.tgz`) — только готовые
установщики, а их полезная нагрузка сжата. Поэтому словарь читается из **macOS-архива**
canary-релиза: там лежат несжатые веб-ассеты сборки.

Итог: `tools/auto_translate.py` всегда сверяется с той же сборкой, что и установленное
приложение, а не с более старым стабильным релизом.

### Точность версии 2.9.1

Для OpenChamber **2.9.1** проверены все ключи из веб-сборки `openchamber-web-2.9.1.tgz`:
добавлены **73 новых ключа** (диалог обмена ссылками, уведомления, аккаунты провайдеров,
настройки визуала, статистика использования). Файл: `translations/2.9.1-extra.json`.

### OpenChamber 2.9.2-canary

Для сборки **2.9.2-canary.20261210.53** добавлены все 849 новых ключей: 723 переведены
через публичный MyMemory API и память переводов (`translations/2.9.2-canary.json`),
126 ключей кластера учётной записи и синхронизации переведены вручную
(`translations/2.9.2-canary-manual.json`). Также исправлены 119 английских строк.

### OpenChamber 2.10.1-canary

Для сборки **2.10.1-canary.20261212.55** добавлены 35 новых ключей (загрузка файлов,
копирование ссылки на сессию, настройки машин и визуала, подтверждение отклонения
заметки) — все переведены вручную в `translations/2.10.1-canary.json`. Три ключа,
удалённых upstream, вычищены.

Покрытие словарей сборки — **100 %** (11 761 ключ). Ключи, которых больше нет
в сборке, автоматически вычищаются; проверка `tools/verify.py` следит за покрытием
и за сохранностью `{плейсхолдеров}`.

### OpenChamber 2.11.2-canary

Для сборки **2.11.2-canary.20261221.66** добавлены 80 новых ключей (аннотации
изображений, закреплённые сообщения, запросы секретов на других машинах,
планировщик, настройки MCP и визуала) — все переведены вручную в
`translations/2.11.2-canary.json`. Покрытие словарей — **100 %** (12 057 ключей),
несовпадений `{плейсхолдеров}` нет.

### OpenChamber 2.11.2-canary.20261222.67

Для сборки **2.11.2-canary.20261222.67** добавлены 129 новых ключей (общие страницы
и входящие, сводка работы, Lead/Squad, стартовый обзор, диалог обновления) — все
переведены вручную в `translations/2.11.2-canary.20261222.json`. Покрытие — **100 %**
(12 176 ключей).

### OpenChamber 2.12.2-canary

Для сборки **2.12.2-canary.20261227.73** словарь синхронизирован с актуальной
веб-сборкой: **11 544 ключа**, покрытие **100 %**, несовпадений плейсхолдеров нет.
В этой сборке переименована внутренняя функция выбора локали, поэтому патчеры
`tools/patch-desktop-212.ps1` и `tools/patch_desktop.py` обновлены — патч снова
накладывается и сторож видит его как здоровый.

### OpenChamber 2.12.1-canary

Для сборки **2.12.1-canary.20261225.71** словарь синхронизирован с новой веб-сборкой
(12 396 ключей, покрытие **100 %**). В 2.12.x минифицированный бандл перешёл на
backtick-строки, поэтому установщик для 2.12+ использует `tools/patch_desktop.py`
(поддерживает оба формата записи строк). Патч проверен на установленной сборке:
чанк `ru-<hash>.js`, штамп `.ru-patch.json`, `node --check` — без ошибок.

### Файлы

| Путь | Что |
|---|---|
| `i18n/messages/ru.ts` | основной словарь / main dictionary |
| `i18n/messages/ru.settings.ts` | словарь настроек / settings dictionary |
| `docs/*.png` | скриншоты-иллюстрации / illustration images |
| `translations/2.9.1-extra.json` | ручные переводы 2.9.1 / manual 2.9.1 translations |
| `translations/2.9.2-canary.json` | переводы 2.9.2-canary / 2.9.2-canary translations |
| `translations/2.9.2-canary-manual.json` | ручные переводы аккаунта и синхронизации / manual account & sync translations |
| `translations/2.10.1-canary.json` | ручные переводы 2.10.1 / manual 2.10.1 translations |
| `translations/2.11.2-canary.json` | ручные переводы 2.11.2 / manual 2.11.2 translations |
| `translations/2.11.2-canary.20261222.json` | ручные переводы сборки 20261222 / manual 20261222 build translations |
| `translations/auto.json` | машинные переводы (на проверку) / auto translations to review |
| `translations/live_keys.json` | ключи текущей сборки / keys of the current build |
| `tools/auto_translate.py` | поиск и перевод новых ключей / find + translate new keys |
| `tools/merge_translations.py` | слияние JSON в TS и чистка / merge JSON into TS + prune |
| `tools/verify.py` | проверка покрытия и плейсхолдеров / coverage + placeholder check |
| `tools/patch_desktop.py` | патч установленного приложения (2.12+ и старый формат, Python) / Python desktop patcher |
| `tools/patch-desktop-212.ps1` | патч 2.12+ без Python (для брендированного установщика) / Python-free 2.12+ patcher |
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

The guard also compares the dictionary hash against the repository: when the published
translation changes, the app is moved to the new dictionary the next time it closes.

### Automation

- `.github/workflows/auto-translate.yml` runs every 6 hours:
  1. merges reviewed translations from `translations/*.json`;
  2. downloads the latest **canary OpenChamber** release from the official
     `openchamber/openchamber/releases/tag/canary` page and finds new English keys;
  3. translates them from the existing translation memory, else via the public MyMemory API
     (no key), writing to `translations/auto.json`;
  4. prunes keys the current build no longer uses;
  5. checks that every `{placeholder}` survived the translation;
  6. commits the result to `main`.

Strings in `translations/auto.json` are machine-generated and should be reviewed by the
owner. Manual translations live in `translations/2.9.1-extra.json`,
`translations/2.9.2-canary*.json` and `translations/2.10.1-canary.json`.

The repository is fully self-contained: it does not sync from third-party dictionaries and
makes no requests to other translation repositories.

### Where the English dictionary comes from

The canary release ships no web tarball (`openchamber-web-*.tgz`) — only installers, whose
payloads are compressed. The dictionary is therefore read from the **macOS archive** of the
canary release, where the uncompressed web assets live.

As a result `tools/auto_translate.py` always compares against the same build the installed
app runs, not against an older stable release.

### 2.9.1 accuracy

For OpenChamber **2.9.1** every key from `openchamber-web-2.9.1.tgz` was checked:
**73 new keys** were added (shared-link dialogs, notifications, provider accounts,
visual settings, usage stats) in `translations/2.9.1-extra.json`.

### OpenChamber 2.9.2-canary

Build **2.9.2-canary.20261210.53** adds 849 new keys: 723 translated via the public
MyMemory API and translation memory (`translations/2.9.2-canary.json`), plus 126 account
and sync keys translated manually (`translations/2.9.2-canary-manual.json`). Another 119
inherited English strings were fixed. Dictionary coverage of the build is **100 %**
(12 176 keys). Keys the build dropped are pruned automatically, and `tools/verify.py`
guards both coverage and `{placeholder}` integrity.

### OpenChamber 2.10.1-canary

Build **2.10.1-canary.20261212.55** adds 35 new keys (file downloads, copying a session
link, machine and visual settings, discard-and-decline confirmation) — all translated
manually in `translations/2.10.1-canary.json`. Three keys removed upstream were pruned.

Dictionary coverage of the build is **100 %** (11 761 keys). Keys the build dropped are
pruned automatically, and `tools/verify.py` guards both coverage and `{placeholder}`
integrity.

### OpenChamber 2.11.2-canary

Build **2.11.2-canary.20261221.66** adds 80 new keys (image annotations, pinned messages,
secret requests on other machines, scheduled tasks, MCP and visual settings) — all
translated manually in `translations/2.11.2-canary.json`. Dictionary coverage is
**100 %** (12 057 keys), with no `{placeholder}` mismatches.

### OpenChamber 2.11.2-canary.20261222.67

Build **2.11.2-canary.20261222.67** adds 129 new keys (shared pages and inbox, work
status breakdown, Lead/Squad, onboarding tour, update dialog) — all translated manually
in `translations/2.11.2-canary.20261222.json`. Dictionary coverage is **100 %**
(12 176 keys).

### OpenChamber 2.12.2-canary

Build **2.12.2-canary.20261227.73** syncs the dictionary with the current web
bundle: **11 544 keys**, **100 %** coverage, no `{placeholder}` mismatches. The
internal locale getter was renamed in this build, so `tools/patch-desktop-212.ps1`
and `tools/patch_desktop.py` were updated — the patch applies again and the guard
reports it healthy.

### OpenChamber 2.12.1-canary

Build **2.12.1-canary.20261225.71** syncs the dictionary with the new web bundle
(12 396 keys, **100 %** coverage). The 2.12.x minified bundle switched to backtick
template literals, so the installer uses `tools/patch_desktop.py` for 2.12+ (it
supports both quote styles). The patch was verified on the installed build: chunk
`ru-<hash>.js`, `.ru-patch.json` stamp, `node --check` all pass.

### Files

| Path | What |
|---|---|
| `i18n/messages/ru.ts` | main dictionary |
| `i18n/messages/ru.settings.ts` | settings dictionary |
| `docs/*.png` | illustration images |
| `translations/2.9.1-extra.json` | manual 2.9.1 translations |
| `translations/2.9.2-canary.json` | 2.9.2-canary translations |
| `translations/2.9.2-canary-manual.json` | manual account & sync translations |
| `translations/2.10.1-canary.json` | manual 2.10.1 translations |
| `translations/2.11.2-canary.json` | manual 2.11.2 translations |
| `translations/2.11.2-canary.20261222.json` | manual 20261222 build translations |
| `translations/auto.json` | machine translations to review |
| `translations/live_keys.json` | keys of the current build |
| `tools/auto_translate.py` | find + translate new keys |
| `tools/merge_translations.py` | merge JSON into TS + prune dead keys |
| `tools/verify.py` | coverage + placeholder check |
| `tools/patch_desktop.py` | desktop patcher (2.12+ and legacy layout, Python) |
| `tools/patch-desktop-212.ps1` | Python-free desktop patcher for 2.12+ (used by the branded installer) |
| `guard/` | local update guard |
| `install*.ps1`, `uninstall*.ps1`, `*.cmd` | installer |

Source of new keys: official [openchamber/openchamber](https://github.com/openchamber/openchamber/releases/tag/canary) releases.
