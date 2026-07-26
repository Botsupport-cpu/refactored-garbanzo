# EstonGram Bot — v3.0 (Все файлы в одной папке)

## ⚡ Возможности
- Фото + текст в одном сообщении
- Custom emoji в тексте через <tg-emoji>
- Покупка юзернеймов (Telegram + Fragment + TON)
- Пополнение звёздами (XTR)
- Админ-панель с полным управлением
- Рассылка всем пользователям
- Просмотр TON-транзакций
- Управление балансами

## 📁 Структура (всё в одной папке)
```
tg_bot_estongram/
├── bot.py                  # Главный файл бота
├── config.py               # Настройки (токен, API ключи)
├── welcome.jpg             # Фото приветствия
├── telegram_service.py     # Проверка username через t.me
├── ton_service.py          # Работа с TON блокчейном
├── fragment_service.py     # Парсинг цен с Fragment
├── requirements.txt        # Зависимости
└── README.md               # Этот файл
```

## 🔧 Настройка

В config.py уже вставлены твои данные:
```python
BOT_TOKEN = "8996678651:AAGLQ8SYygSbYB7vWuuXHK4NHQxoB_rOK0Q"
ADMIN_IDS = [6447288750, 8646782347]
TON_CENTER_API_KEY = "66954450c067032f6741f25ecdbfd479fe74a772ad19b5fe6dc6fb48ac0d3dca"
```

### Осталось только:
```python
TON_WALLET_ADDRESS = "ВСТАВЬ_СЮДА_TON_АДРЕС"
```

## 💎 Где взять TON-кошелёк и адрес?

### Способ 1: Через @wallet в Telegram — САМЫЙ ПРОСТОЙ
1. Открой бота @wallet в Telegram
2. Нажми «Пополнить» → выбери TON
3. Нажми «Показать адрес» или «Скопировать адрес»
4. Адрес выглядит так: EQxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx или UQ...
5. Вставь его в config.py в строку TON_WALLET_ADDRESS

### Способ 2: Через Tonkeeper
1. Скачай Tonkeeper из App Store / Google Play
2. Создай кошелёк (сохрани сид-фразу!)
3. Нажми «Получить» → TON → скопируй адрес
4. Вставь в config.py

## 🚀 Запуск в Pydroid3
```bash
pip install -r requirements.txt
python bot.py
```

## 🛠 Админ-панель
Отправь боту команду /admin (только для ADMIN_IDS)

| Раздел | Описание |
|--------|----------|
| 📊 Статистика | Пользователи, заказы, балансы |
| 📋 Заказы | Просмотр и управление статусами |
| 💰 Балансы | Топ пользователей + редактирование |
| 📢 Рассылка | Массовая рассылка всем юзерам |
| ⛓ TON Транзакции | Последние входящие платежи |

## ⚠️ ВАЖНО: Твой токен
Ты отправил реальный токен в чат. Срочно смени его:
1. @BotFather → /revoke → твой бот → получи новый токен
2. Обнови config.py
