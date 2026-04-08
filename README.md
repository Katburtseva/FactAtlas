# FactAtlas Bot

Telegram-бот на Python, который отправляет интересные и необычные факты о странах на русском языке.

Сейчас в базе:
- 193 страны
- 1290+ фактов
- защита от повторов уже выданных фактов
- обычные команды в личке и группе
- inline-режим через `@FactAtlas_bot`
- эмодзи флагов рядом со странами

## Возможности

- `/fact` — случайный новый факт
- `/fact страна` — факт о конкретной стране
- `/countries` — список доступных стран
- `/start` — инструкция
- inline-вызов в любом чате:
  - `@FactAtlas_bot Япония`
  - `@FactAtlas_bot Исландия`

В inline-режиме факт не показывается заранее в подсказке, а появляется только после отправки сообщения в чат.

## Структура проекта

- `bot.py` — основной код бота
- `facts_data.py` — основная база фактов
- `facts_extra.py` — дополнительная база фактов
- `flags_data.py` — карта стран и эмодзи флагов
- `used_facts.json` — локальная история уже выданных фактов
- `bot_state.json` — локальное состояние offset для Telegram

## Запуск

Требования:
- Python 3.10+

Запуск в PowerShell:

```powershell
$env:TELEGRAM_BOT_TOKEN="ВАШ_НОВЫЙ_ТОКЕН"
python bot.py
```

## Важно про токен

Если токен уже где-то публиковался или отправлялся в чат, его лучше перевыпустить через `@BotFather` и использовать новый.

Никогда не сохраняй токен в коде и не загружай его в GitHub.

## Публикация на GitHub

Перед публикацией проверь:
- токен не записан в файлах проекта
- в репозиторий не попадают `bot_state.json`, `used_facts.json`, логи и `__pycache__`
- бот запускается локально командой `python bot.py`

Пример команд:

```powershell
git init
git add .
git commit -m "Initial commit: FactAtlas Telegram bot"
git branch -M main
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

## Деплой на Render

Для этого бота на Render нужен не `Web Service`, а именно `Background Worker`, потому что бот работает через polling и не открывает HTTP-порт.

### Вариант 1: через `render.yaml`

В проект уже добавлен файл [render.yaml](d:/botiki/факты2/render.yaml).

Шаги:
- запушить проект на GitHub
- в Render нажать `New +`
- выбрать `Blueprint`
- подключить репозиторий
- при создании сервиса задать переменную окружения `TELEGRAM_BOT_TOKEN`
- дождаться деплоя

### Вариант 2: вручную

Если создаешь сервис руками:
- тип сервиса: `Background Worker`
- environment: `Python`
- build command:

```text
python -m py_compile bot.py facts_data.py facts_extra.py flags_data.py
```

- start command:

```text
python bot.py
```

- environment variable:

```text
TELEGRAM_BOT_TOKEN=твой_новый_токен
```

Важно:
- не выбирай `Web Service`
- бот не использует `PORT`
- токен нужно добавить в `Environment`, а не в код

## Лицензия

Пока лицензия не добавлена. Если хочешь, можно выбрать, например, `MIT`.
