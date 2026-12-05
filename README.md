Telegram Shop Bot

Telegram-бот интернет-магазина, разработанный на Python с использованием aiogram и SQLite.

Функционал

- Просмотр каталога товаров.
- Добавление товаров в корзину.
- Оформление заказов.
- Просмотр истории собственных заказов.
- Расчёт стоимости заказа.
- Хранение данных в SQLite.

Технологический стек

- Python 3.13.14
- aiogram 3.33.0
- aiosqlite 0.22.1
- python-dotenv 1.2.4
- SQLite

Установка и запуск

git clone https://github.com/Munir-Yasnost/telegram-shop-bot.git
cd telegram-shop-bot
python -m venv .venv

Активация окружения в Windows:

.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Создайте файл ".env" по образцу ".env.example" и укажите токен Telegram-бота.

python main.py

Структура проекта

- "main.py" — основная логика бота.
- "data_base.py" — взаимодействие с базой данных.
- "requirements.txt" — зависимости проекта.
- ".env.example" — шаблон конфигурации.
- ".gitignore" — исключения Git.