OpenChamber RU Guard — сохранение русского перевода после обновлений
====================================================================

Почему перевод пропадал
-----------------------
Перевод не встроен в OpenChamber. Установщик из репозитория
  https://github.com/mdn77/openchamber-russian
патчит файлы в:
  %LOCALAPPDATA%\Programs\@openchamberelectron\resources\web-dist\assets
и создаёт там чанк ru-<hash>.js и штамп .ru-patch.json.
Автообновление OpenChamber перезаписывает эту папку — патч исчезает.

Что сделано
-----------
Создана задача планировщика «OpenChamber RU Guard»:
  - запускается при логине и каждые 15 минут;
  - сверяет версию приложения со штампом .ru-patch.json и проверяет метки патча;
  - сверяет хеш словаря с репозиторием — если перевод изменился, патч считается
    устаревшим и будет наложен заново;
  - если патча нет (например, после обновления), скачивает свежий установщик
    из ветки main и накладывает перевод заново;
  - если OpenChamber или его сервер запущен — ждёт закрытия приложения
    (до 8 часов) и патчит сразу после выхода, не прерывая сессию.

Файлы
-----
  guard.ps1      — basic logic (privately, without disturbing the user)
  setup-task.ps1 — (re)registration of the scheduled task
  repair.cmd     — np force close OC and apply the translation right now
  status.cmd     — just check the status without changing anything
  guard.log      — log of checks and repairs

Как проверить
-------------
  status.cmd  — must show "Russian patch healthy" and the current version.

Если нужно переустановить задачу:
  powershell -ExecutionPolicy Bypass -File setup-task.ps1

Перевод обновляется из ветки main репозитория установщика — повторный запуск
guard всегда подтягивает актуальные словари. Для своей ветки/зеркала можно
задать переменную OC_RU_SOURCE с адресом репозитория.
