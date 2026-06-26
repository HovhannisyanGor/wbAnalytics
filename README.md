# WB Analytics — MVP (Фаза 1: отслеживание товаров)

Веб-сервис аналитики для продавцов Wildberries: упрощённый и более дешёвый
аналог MPStats. Продавец добавляет артикулы (`nm_id`) своих и конкурентных
товаров, система регулярно собирает по ним метрики и показывает динамику на
дашборде с графиками.

Это **Фаза 1**: регистрация/вход, отслеживание товаров по артикулу, ежедневный
сбор снапшотов + ручное «обновить сейчас», дашборд и графики истории.

## Возможности

- Регистрация и вход по email + паролю (JWT: access + refresh, bcrypt).
- Добавление товара по артикулу WB — сразу делается первый снапшот.
- Снапшот по каждому товару: цена, цена со скидкой, рейтинг, число отзывов,
  суммарный остаток на складах и **две оценки продаж в день**.
- Ежедневный автоматический сбор (Celery Beat) + ручной запуск.
- Дашборд со списком товаров и текущими метриками.
- Страница товара: графики истории (цена, отзывы, оценка продаж, рейтинг) за
  выбранный период на Recharts.

## Стек

| Слой | Технологии |
|------|-----------|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic |
| БД | PostgreSQL 15 (docker-compose) |
| Планировщик | Celery + Redis + Celery Beat |
| Скрапинг | HTTP к публичному JSON WB (`card.wb.ru/cards/v4/detail`) + Playwright как fallback |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS + Recharts |
| Auth | JWT (access + refresh), bcrypt |

## Структура

```
.
├── backend/                 FastAPI + SQLAlchemy + Alembic + Celery
│   ├── app/
│   │   ├── main.py          FastAPI app
│   │   ├── config.py        Настройки (Pydantic Settings)
│   │   ├── database.py      Engine / session / Base
│   │   ├── models.py        users, tracked_products, product_snapshots
│   │   ├── schemas.py       Pydantic-схемы
│   │   ├── security.py      bcrypt + JWT
│   │   ├── deps.py          Зависимости (текущий пользователь)
│   │   ├── scraper.py       Сбор метрик из JSON WB (+ Playwright fallback)
│   │   ├── sales.py         Две оценки продаж
│   │   ├── services.py      Создание снапшота (общее для API и Celery)
│   │   ├── routers/         auth, products
│   │   ├── celery_app.py    Celery + Beat
│   │   └── tasks.py         Задачи сбора
│   ├── alembic/             Миграции
│   ├── scripts/test_scraper.py   Проверка скрапера на реальном артикуле
│   ├── requirements.txt
│   └── .env.example
├── frontend/                React + Vite + TS
│   ├── src/
│   └── .env.example
├── docker-compose.yml       postgres + redis
└── README.md
```

## Требования

- Python **3.11+** (проверено также на 3.13)
- Node.js **18+** и npm
- PostgreSQL 15 и Redis — через Docker **или** Homebrew (см. ниже)

## Запуск

### 1. Postgres + Redis

Нужны PostgreSQL 15 на `localhost:5432` (пользователь `wb`, пароль `wb`, БД `wb`)
и Redis на `localhost:6379`. Подойдёт любой вариант:

**Вариант A — Docker** (используется `docker-compose.yml` в корне):

```bash
docker compose up -d          # старый Docker: docker-compose up -d
```

**Вариант B — Homebrew (без Docker, macOS):**

```bash
brew install postgresql@15 redis
brew services start postgresql@15
brew services start redis

# создать роль и БД (один раз)
PGBIN=/opt/homebrew/opt/postgresql@15/bin
"$PGBIN/psql" -d postgres -c "CREATE ROLE wb LOGIN PASSWORD 'wb';"
"$PGBIN/createdb" -O wb wb
```

### 2. Backend

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# (опционально) браузер для Playwright-fallback
playwright install chromium

cp .env.example .env
# Сгенерируйте JWT-секрет и впишите в .env:
python -c "import secrets; print(secrets.token_urlsafe(48))"

# Применить миграции
alembic upgrade head

# Запустить API
uvicorn app.main:app --reload --port 8000
```

API: <http://localhost:8000>, документация: <http://localhost:8000/docs>.

### 3. Celery (сбор данных)

В двух отдельных терминалах (с активированным venv, из `backend/`):

```bash
# Воркер (concurrency=1 — бережно к антиботу WB)
celery -A app.celery_app:celery_app worker --loglevel=info --concurrency=1

# Планировщик ежедневного сбора (03:00 UTC)
celery -A app.celery_app:celery_app beat --loglevel=info
```

### 4. Frontend

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_URL=http://localhost:8000
npm run dev
```

Приложение: <http://localhost:5173>.

## Как пользоваться

1. Откройте <http://localhost:5173>, зарегистрируйтесь и войдите.
2. На дашборде введите артикул WB (`nm_id`), например `179198634`, и нажмите
   «Добавить» — сразу появится первый снапшот с реальными цифрами.
3. Кнопка `⟳` в строке — ручной сбор снапшота прямо сейчас.
4. Клик по названию товара — графики истории за 7 / 30 / 90 дней / всё время.

## API

Все `/products/*` требуют заголовок `Authorization: Bearer <access_token>` и
работают только над товарами текущего пользователя.

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register` | Регистрация |
| POST | `/auth/login` | Вход → access + refresh |
| POST | `/auth/refresh` | Обновление токенов |
| GET | `/products` | Список товаров с последним снапшотом |
| POST | `/products` | Добавить по артикулу (делает первый снапшот) |
| DELETE | `/products/{id}` | Удалить товар |
| GET | `/products/{id}/snapshots?from=&to=` | История для графиков |
| POST | `/products/{id}/refresh` | Ручной сбор снапшота |

## Логика сбора данных

### Источник

Основной источник — публичный JSON карточки WB:

```
https://card.wb.ru/cards/v4/detail?appType=1&curr=rub&dest=-1257786&spp=30&nm={article}
```

> Эндпоинт был проверён на реальных артикулах. Прежний путь `cards/v2/detail`
> сейчас отдаёт **404**, актуальная версия — **v4**. WB периодически меняет
> формат, поэтому весь разбор сосредоточен в `app/scraper.py`.

Что и откуда берётся в ответе:

- **Цена**: `products[].sizes[].price.{basic, product}` — в **копейках**.
  `basic` → цена без скидки, `product` → цена со скидкой (делим на 100).
- **Рейтинг**: `reviewRating`; **отзывы**: `feedbacks`.
- **Остаток**: сумма `products[].sizes[].stocks[].qty` по всем складам.
  Поле `totalQuantity` **не используется** — это «заглушка» (равна 50 у любого
  товара в наличии), а не реальный остаток.
- Сырой остаток по складам сохраняется в `product_snapshots.raw_stock_json`,
  чтобы можно было пересчитать оценки задним числом.

Playwright из `wb_parser.py` (антибот: свой User-Agent, рандомные задержки,
подмена `navigator.webdriver`, частичное совпадение CSS-классов) подключается
**только как fallback**, если JSON-запрос не удался.

### Две оценки продаж

WB не отдаёт реальные продажи — считаем косвенно по дельте между снапшотами и
храним оба варианта, нормализованные **на продажи в день**:

1. **По остаткам (основной, точнее):**
   `sales_by_stock = max(0, остаток_было − остаток_стало)`.
   Рост остатка = завоз, не уходим в минус (продажи за интервал = 0).
2. **По отзывам (вспомогательный):**
   `sales_by_reviews = (отзывы_стало − отзывы_было) / conversion_rate`,
   где `conversion_rate` — доля покупателей, оставляющих отзыв (≈ 0.03–0.07,
   по умолчанию **0.05**, настраивается в `.env`).

У первого снапшота оценок нет (`null`) — нет предыдущей точки для дельты.

### Антибот

- Рандомные задержки `COLLECT_DELAY_MIN..MAX` (2–8 сек) между запросами.
- Сбор по всем товарам — через очередь Celery со **смещением** старта каждой
  задачи (не пачкой), воркер с `--concurrency=1`.
- Опциональный прокси: `WB_PROXY` в `.env`.

## Конфигурация (`backend/.env`)

См. `backend/.env.example`. Ключевые переменные:

| Переменная | Назначение |
|-----------|-----------|
| `DATABASE_URL` | Подключение к Postgres |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | Redis для Celery |
| `JWT_SECRET` | Секрет для подписи токенов |
| `CONVERSION_RATE` | Доля отзывов для оценки продаж (по умолчанию 0.05) |
| `WB_DEST` | Код региона (фиксирует набор складов для сопоставимости) |
| `WB_PROXY` | Прокси (опционально) |

## Проверка скрапера отдельно

```bash
cd backend
source .venv/bin/activate
python scripts/test_scraper.py 179198634 834329534
```

Выведет реальные метрики по артикулам и демонстрацию обеих оценок продаж.

## Не входит в Фазу 1

Платежи, email/Telegram-уведомления, анализ ниш/категорий/ключевых слов,
AI-функции, Ozon, несколько магазинов на аккаунт, отслеживание позиции в поиске
— это будущие фазы.
