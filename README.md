# genshin-cafe-tg-bot

Минимальный Telegram-бот для мониторинга свободных слотов бронирования в Genshin Cafe (Москва).

## Что делает бот

- Команда `/start` сохраняет ваш Telegram ID и включает мониторинг уведомлений.
- Бот с заданным интервалом проверяет страницу бронирования.
- Если появляются **новые** свободные слоты, бот отправляет уведомление.
- Один и тот же слот не дублируется в каждом цикле.
- Если слот исчез и позже появился снова, это считается новым событием и уведомление придёт повторно.

## Как определяется источник данных

В `monitor.py` реализован такой порядок:

1. Загружается страница бронирования.
2. Из inline/script-кода извлекаются кандидаты на API/XHR endpoint.
3. Если API endpoint найден и возвращает JSON со слотами, используются эти данные.
4. Если API недоступен или не найден, используется fallback-парсинг данных из HTML.

> В текущей sandbox-среде не удалось напрямую открыть `sayly.ru` (DNS недоступен), поэтому endpoint нельзя зафиксировать заранее в коде без риска выдумать его. Реализован универсальный безопасный подход: сначала API discovery, затем HTML fallback.

## Установка

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

## Настройка `.env`

```env
BOT_TOKEN=your_telegram_bot_token
BOOKING_URL=https://sayly.ru/genshincafe_moscow/sneznaia-nacinaetsia-s-kofe
CHECK_INTERVAL=60
REQUEST_TIMEOUT=15
STATE_FILE=state.json
```

- `BOT_TOKEN` — токен Telegram-бота.
- `CHECK_INTERVAL` — интервал проверки в секундах (по умолчанию 60).
- `REQUEST_TIMEOUT` — timeout HTTP-запросов.
- `STATE_FILE` — JSON-файл состояния (подписчики + слоты предыдущей проверки).

## Как создать Telegram-бота

1. Откройте [@BotFather](https://t.me/BotFather).
2. Выполните `/newbot` и создайте бота.
3. Скопируйте токен и вставьте в `BOT_TOKEN` в `.env`.

## Запуск

```bash
python bot.py
```

## Как работает обнаружение новых слотов

Состояние хранится в JSON:

- `previous_slots` — набор слотов из прошлой успешной проверки.
- `current_slots` — набор слотов из текущей проверки.
- `new_slots = current_slots - previous_slots`.

Уведомления отправляются только для `new_slots`, после чего `previous_slots` обновляется.
Состояние сохраняется на диск, поэтому после перезапуска бот не спамит уже известными слотами.

## Тесты

```bash
python -m unittest discover -s tests
```
