# Telegram Bot для продажи одежды

Это простой стартовый проект Telegram-бота для магазина одежды на Python с библиотекой `pyTelegramBotAPI`.

## Установка

1. Перейдите в папку проекта:
   ```bash
   cd "c:\\Users\\asus\\OneDrive\\Desktop\\КЛИЕНТ"
   ```
2. Создайте виртуальное окружение и активируйте его.
3. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```

## Настройка токена

1. Скопируйте `example.env` в `.env`.
2. В `example.env` оставьте только шаблонные значения, а реальные токены и ключи храните в `.env`.
3. Замените `PUT_YOUR_TOKEN_HERE` в `.env` на токен вашего бота.
4. Если хотите использовать OpenAI, задайте `OPENAI_API_KEY=...`.
5. Если хотите использовать ключ Google API / Gemini, задайте `GOOGLE_API_KEY=...` и при необходимости `GOOGLE_AI_MODEL=models/text-bison-001`.
6. Для доступа к админ-панели и получения уведомлений о новом заказе укажите `ADMIN_IDS=123456789` (ID администратора Telegram) в файле `.env`.
7. Никогда не публикуйте реальные ключи в открытых репозиториях.

## Запуск

```bash
python bot.py
```

## Что реализовано

- Стартовое меню: Каталог, Корзина, Аккаунт, Ассистент, О нас, Контакты
- Команды: `/start`, `/help`, `/catalog`, `/cart`, `/account`, `/assistant`, `/admin`
- Каталог по категориям (без ввода кода — выбор товара из списка)
- Оформление заказа: фото размера → размер → комментарий → ожидание ответа
- Аккаунт с реферальной ссылкой и купонами при приглашении друга
- Корзина товаров и админ-панель заказов

## Дальше

Можно расширить бота:
- добавление корзины и оформления заказа
- поддержка оплаты через Telegram
- хранение товаров в базе данных
- панель администратора для управления ассортиментом

## Запуск 24/7

### Linux

В каталоге `deploy/` есть пример `systemd`-сервиса `bot.service`.

1. Скопируйте `deploy/bot.service` в `/etc/systemd/system/`.
2. Отредактируйте `User`, `WorkingDirectory`, `ExecStart`, `EnvironmentFile` под свой путь.
3. Выполните:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable bot.service
   sudo systemctl start bot.service
   sudo systemctl status bot.service
   ```

### Windows

В каталоге `deploy/` есть скрипты `run_bot.ps1` и `setup_windows_task.ps1`.

1. Откройте PowerShell в папке проекта:
   ```powershell
   cd "C:\Users\asus\OneDrive\Desktop\КЛИЕНТ"
   ```
2. Запустите `run_bot.ps1` для тестового запуска:
   ```powershell
   powershell -ExecutionPolicy Bypass -File deploy\run_bot.ps1
   ```
3. Если всё работает, создайте автозапуск через задачу планировщика:
   ```powershell
   powershell -ExecutionPolicy Bypass -File deploy\setup_windows_task.ps1
   ```

Скрипт `run_bot.ps1` создаст виртуальное окружение, установит зависимости и будет перезапускать `bot.py`, если он остановится.

### Docker / сервер

Добавлен `Dockerfile` для развёртывания на любом сервере с Docker.

1. Скопируйте проект на сервер или хостинг с Docker.
2. Создайте `.env` с токенами и ключами.
3. Соберите образ:
   ```bash
   docker build -t twins-shop-bot .
   ```
4. Запустите контейнер с переменными окружения:
   ```bash
   docker run -d --restart unless-stopped \
     --env-file .env \
     --name twins-shop-bot \
     twins-shop-bot
   ```

Это самый простой способ держать бот работающим постоянно на удалённом сервере.

## Запуск 24/7 на Linux

В каталоге `deploy/` есть пример systemd-сервиса и скрипт для запуска.

1. Скопируйте `deploy/bot.service` в `/etc/systemd/system/`.
2. Отредактируйте в нём `User`, `WorkingDirectory`, `ExecStart`, `EnvironmentFile` под свой путь.
3. Перейдите в папку проекта и создайте виртуальное окружение:
   ```bash
   cd /home/youruser/КЛИЕНТ
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Включите и запустите сервис:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable bot.service
   sudo systemctl start bot.service
   sudo systemctl status bot.service
   ```

Если нужно запустить вручную для теста, используйте `deploy/run_bot.sh`:
```bash
bash deploy/run_bot.sh
```
