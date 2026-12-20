# Dark UI Registration App

Современная форма регистрации с тёмным минималистичным интерфейсом (Dark UI), плавными микроанимациями и разделением на **FastAPI** (backend) и **Vue 3** (frontend).

## Структура проекта

```text
registration-app/
├── backend/
│   ├── app/
│   │   ├── config.py       # Конфигурация путей и CORS
│   │   ├── database.py     # Инициализация и подключения SQLite (WAL)
│   │   ├── main.py         # FastAPI-приложение, API-роуты и статика
│   │   ├── schemas.py      # Pydantic-схемы и валидация
│   │   └── security.py     # Хеширование паролей Argon2id
│   ├── tests/
│   │   └── test_registration.py
│   └── requirements.txt
└── frontend/
    ├── vendor/
    │   └── vue.esm-browser.prod.js
    ├── app.js              # Vue 3 Composition API логика и валидация
    ├── index.html          # Разметка формы и состояний
    └── styles.css          # Dark UI, анимации, эффекты свечения и адаптивность
```

## Запуск

Из папки `registration-app`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

После запуска откройте в браузере: `http://127.0.0.1:8000`

## Запуск тестов

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests\test_registration.py -v
```
