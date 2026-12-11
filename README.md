# OpenChamber — русский перевод / Russian translation

[English below](#english)

## Русский

Публичный репозиторий с русским переводом OpenChamber Desktop. Сделан, чтобы перевод
не слетал после обновлений и не зависел от ключей и секретов: используется только
встроенный `GITHUB_TOKEN` GitHub Actions.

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
  1. подтягивает словари и установщик из публичного upstream `kotobarsik/openchamber-ru-installer`;
  2. меняет адреса загрузки на этот репозиторий;
  3. сливает проверенные ручные переводы из `translations/*.json`;
  4. скачивает последний релиз OpenChamber, находит новые английские ключи;
  5. переводит их по памяти существующих переводов, а при отсутствии — через публичный
     MyMemory API (без ключа), пишет результат в `translations/auto.json`;
  6. коммитит изменения в `main`.

Строки из `translations/auto.json` — машинные, их стоит проверить владельцу.
Настоящие ручные переводы лежат в `translations/2.9.1-extra.json`.

### Точность версии 2.9.1

Для OpenChamber **2.9.1** проверены все ключи из веб-сборки `openchamber-web-2.9.1.tgz`:
добавлены **73 новых ключа** (диалог обмена ссылками, уведомления, аккаунты провайдеров,
настройки визуала, статистика использования). Файл: `translations/2.9.1-extra.json`.
Словари upstream покрывают остальные ключи; после слияния перевод полный.

### OpenChamber 2.9.2-canary

Для сборки **2.9.2-canary.20261210.53** добавлены все 849 новых ключей: 723 переведены
через публичный MyMemory API и памяти переводов (`translations/2.9.2-canary.json`),
126 ключей кластера учётной записи и синхронизации переведены вручную
(`translations/2.9.2-canary-manual.json`). Также исправлены 119 английских строк,
унаследованных от upstream. Покрытие словарей новой сборки — 100 %.

### Файлы

| Путь | Что / What |
|---|---|
| `i18n/messages/ru.ts` | основной словарь / main dictionary |
| `i18n/messages/ru.settings.ts` | словарь настроек / settings dictionary |
| `translations/2.9.1-extra.json` | ручные переводы 2.9.1 / manual 2.9.1 translations |
| `translations/auto.json` | машинные переводы (на проверку) / auto translations to review |
| `tools/sync_upstream.py` | синхронизация upstream / upstream sync |
| `tools/auto_translate.py` | поиск и перевод новых ключей / find + translate new keys |
| `tools/merge_translations.py` | слияние JSON в TS / merge JSON into TS |
| `guard/` | локальная защита от обновлений / local update guard |
| `install*.ps1`, `uninstall*.ps1`, `*.cmd` | установщик из upstream / upstream installer |

Источник перевода: [kotobarsik/openchamber-ru-installer](https://github.com/kotobarsik/openchamber-ru-installer).
Релиз OpenChamber: [openchamber/openchamber](https://github.com/openchamber/openchamber/releases).

---

## English

Public repository with a Russian translation for OpenChamber Desktop. It keeps the
translation after app updates and needs **no personal API keys or secrets** — GitHub Actions
uses only its built-in `GITHUB_TOKEN`.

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
  1. sync dictionaries and installer from public upstream `kotobarsik/openchamber-ru-installer`;
  2. rewrite download URLs to this repository;
  3. merge reviewed translations from `translations/*.json`;
  4. download the latest OpenChamber release and find new English keys;
  5. translate them from the existing translation memory, else via the public MyMemory API
     (no key), writing to `translations/auto.json`;
  6. commit the result to `main`.

Strings in `translations/auto.json` are machine-generated and should be reviewed by the
owner. Reviewed manual translations live in `translations/2.9.1-extra.json`.

### 2.9.1 accuracy

For OpenChamber **2.9.1** every key from `openchamber-web-2.9.1.tgz` was checked:
**73 new keys** were added (shared-link dialogs, notifications, provider accounts,
visual settings, usage stats) in `translations/2.9.1-extra.json`. Combined with the
upstream dictionaries, the translation is complete.

### OpenChamber 2.9.2-canary

Build **2.9.2-canary.20261210.53** adds 849 new keys: 723 translated via the public
MyMemory API and translation memory (`translations/2.9.2-canary.json`), plus 126 account
and sync keys translated manually (`translations/2.9.2-canary-manual.json`). Another 119
inherited English strings were fixed. The new build's dictionaries are 100 % covered.

### Files

| Path | What |
|---|---|
| `i18n/messages/ru.ts` | main dictionary |
| `i18n/messages/ru.settings.ts` | settings dictionary |
| `translations/2.9.1-extra.json` | manual 2.9.1 translations |
| `translations/auto.json` | machine translations to review |
| `tools/sync_upstream.py` | upstream sync |
| `tools/auto_translate.py` | find + translate new keys |
| `tools/merge_translations.py` | merge JSON into TS dictionaries |
| `guard/` | local update guard |
| `install*.ps1`, `uninstall*.ps1`, `*.cmd` | upstream installer |

Translation source: [kotobarsik/openchamber-ru-installer](https://github.com/kotobarsik/openchamber-ru-installer).
OpenChamber releases: [openchamber/openchamber](https://github.com/openchamber/openchamber/releases).
