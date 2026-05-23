# Telegram Business Rhyme Bot

Продовый Telegram-бот на Python 3.11+ с `aiogram 3.x`, работающий только через webhook.

Что умеет:

- принимает `business_message`
- отслеживает `business_connection`
- отвечает от лица business-аккаунта через `business_connection_id`
- генерирует короткие рифмованные ответы через OpenAI Responses API
- готов к деплою на Render

## Стек

- Python 3.11+
- aiogram 3.28.2
- aiohttp 3.13.5
- openai 2.38.0

## Структура

```text
.
├── main.py
├── config.py
├── requirements.txt
├── Procfile
├── render.yaml
├── .env.example
├── handlers/
│   ├── __init__.py
│   ├── business.py
│   ├── common.py
│   └── errors.py
└── services/
    ├── __init__.py
    ├── business_connections.py
    └── openai_service.py
```

## Переменные окружения

Создайте `.env` по образцу `.env.example`.

Минимально нужны:

```env
TELEGRAM_BOT_TOKEN=123456:telegram-token
OPENAI_API_KEY=sk-...
WEBHOOK_BASE_URL=https://your-app.onrender.com
WEBHOOK_SECRET=super-secret-token
```

На Render можно не задавать `WEBHOOK_BASE_URL` вручную:
код умеет брать `RENDER_EXTERNAL_URL` автоматически.

Если вы используете текущий ключ от `codex.sale`, вместо `OPENAI_API_KEY`
можно передать `CODEX_API_KEY`, а `AI_BASE_URL` оставить `https://codex.sale/v1`.

Если вы используете OpenAI-совместимый прокси, можно переопределить:

```env
OPENAI_BASE_URL=https://your-provider.example/v1
OPENAI_MODEL=gpt-5.4
OPENAI_REASONING_EFFORT=xhigh
```

Проект также понимает старые совместимые переменные:

- `AI_BASE_URL`
- `AI_MODEL`
- `AI_REASONING_EFFORT`
- `AI_API_KEY`
- `CODEX_API_KEY`

## Локальный запуск

1. Установите Python 3.11+
2. Создайте виртуальное окружение
3. Установите зависимости
4. Поднимите публичный HTTPS URL через Render или туннель
5. Запустите приложение

Пример:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Render деплой

### Вариант 1. Через `render.yaml`

1. Залейте проект в GitHub
2. В Render нажмите `New +` -> `Blueprint`
3. Выберите репозиторий
4. Render прочитает `render.yaml`
5. Добавьте секреты:
   `TELEGRAM_BOT_TOKEN`, `WEBHOOK_SECRET`
6. Добавьте один AI-ключ:
   `OPENAI_API_KEY` для OpenAI
   или `CODEX_API_KEY` для `codex.sale`
7. `WEBHOOK_BASE_URL` можно не задавать, если используете стандартный `onrender.com` URL
8. После деплоя сервис стартует командой `python main.py`

### Вариант 2. Через обычный Web Service

Параметры:

- Runtime: `Python 3`
- Build Command: `pip install -r requirements.txt`
- Start Command: `python main.py`
- Health Check Path: `/healthz`

Переменные:

- `TELEGRAM_BOT_TOKEN`
- `OPENAI_API_KEY` или `CODEX_API_KEY`
- `WEBHOOK_SECRET=<random-secret>`
- `PORT=10000` не задавайте вручную, Render подставит сам

`WEBHOOK_BASE_URL` нужен только если вы хотите явно переопределить URL.

## Webhook настройка

Бот сам вызывает `setWebhook` на старте.

### Через BotFather

1. Включите у бота business mode / secretary mode
2. Убедитесь, что у бота есть права на ответы от business-аккаунта
3. После деплоя просто перезапустите сервис, webhook выставится автоматически

### Через curl

Если хотите выставить webhook руками:

```bash
curl -X POST "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://your-app.onrender.com/webhook",
    "secret_token": "your-secret-token",
    "allowed_updates": [
      "message",
      "business_connection",
      "business_message",
      "edited_business_message",
      "deleted_business_messages"
    ],
    "drop_pending_updates": false
  }'
```

Проверка:

```bash
curl "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getWebhookInfo"
```

## Что важно для Telegram Business

1. В `@BotFather` включите business mode / secretary mode
2. Подключите бота к бизнес-аккаунту Telegram
3. Дайте права на чтение и ответы
4. Бот отвечает через `business_connection_id`, а не обычным `sendMessage` без контекста

## Поведение бота

- на `business_message` отвечает рифмами
- на `/reset` сбрасывает память диалога
- логирует `business_connection`
- ретраит запросы в OpenAI при временных сбоях
- не использует polling вообще

## Ограничения

- память диалога хранится в памяти процесса
- после рестарта Render история диалога сбросится
- если нужен state между рестартами, следующим шагом можно добавить Redis/Postgres
