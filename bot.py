import html
import json
import os
import re
import secrets
import urllib.request
import urllib.error
from datetime import datetime
from dotenv import load_dotenv
import telebot
try:
    import openai
except ImportError:
    openai = None
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove

load_dotenv()
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
GOOGLE_AI_MODEL = os.getenv('GOOGLE_AI_MODEL', 'models/text-bison-001')

if not TOKEN:
    raise RuntimeError('TELEGRAM_BOT_TOKEN is not set. Copy example.env to .env and add your token.')

if OPENAI_API_KEY and openai is not None:
    openai.api_key = OPENAI_API_KEY

bot = telebot.TeleBot(TOKEN, parse_mode='HTML')

# Логирование
DEBUG_LOG_FILE = 'bot_debug.log'

def log_debug(msg):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_line = f'[{timestamp}] {msg}\n'
    # Только в файл, не в консоль
    try:
        with open(DEBUG_LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_line)
    except:
        pass

log_debug('=== BOT STARTED ===')

CARTS_FILE = 'carts.json'
ORDERS_FILE = 'orders.json'
ACCOUNTS_FILE = 'accounts.json'
PENDING_REFS_FILE = 'pending_refs.json'

MAIN_MENU_BUTTONS = frozenset({
    'Каталог одежды из канала', 'Каталог одежды', 'Каталог', 'Корзина', 'Аккаунт', 'Ассистент', 'О нас', 'Контакты',
})

REFERRAL_PREFIX = 'ref_'
REFERRAL_DISCOUNT_PERCENT = 5
NEW_USER_REFERRAL_BONUS_PERCENT = 5
MAX_COMMENT_LENGTH = 1000
MAX_SIZE_LENGTH = 50

CATEGORY_LABELS = {
    'headwear': 'Головные уборы',
    'tshirts': 'Футболки',
    'polo': 'Поло',
    'bottoms': 'Низ',
    'accessories': 'Аксессуары',
}
# Уведомления об оформлении заказа будут отправляться всем Telegram ID,
# указанным в ADMIN_IDS в файле .env.
ADMIN_IDS = [int(x) for x in os.getenv('ADMIN_IDS', '').split(',') if x.strip().isdigit()]
pending_checkout = {}
pending_payment = {}
pending_payment_method = {}
pending_product_selection = {}
pending_referral_signup = {}
pending_admin_replies = {}  # {admin_id: {'order_id': ..., 'customer_id': ..., 'order': {...}}}
pending_customer_support = {}  # {customer_id: {'step': 'await_message', 'order_id': ...}}
pending_assistant = {}
pending_custom_payment = {}
pending_customer_replies = {}  # {customer_id: {'order_id': ..., 'step': 'await_reply'}}
pending_customer_conversation = {}  # {customer_id: {'order_id': ..., 'admin_id': ...}} - customer in active conversation with admin
_bot_username_cache = None
_last_inline_message_id = {}  # {chat_id: message_id} - отслеживание последнего сообщения с inline-кнопками

# Способы оплаты
PAYMENT_METHODS = {
    'card': {'name': '💳 По карте', 'desc': 'Оплата картой онлайн'},
    'transfer': {'name': '🏦 Банковский перевод', 'desc': 'Переводом на счет магазина'},
    'cash': {'name': '💵 При получении', 'desc': 'Оплата наличными при доставке'},
}

# Реквизиты для оплаты по карте
CARD_PAYMENT = {
    'card_number': '5614681259412991',
    'owner_name': 'Мирсобитов Сарвар',
}


products = {
    'headwear': [
        {'name': 'Кепка Classic', 'price': 800, 'code': 'HAT1', 'photo': 'фотки/hat1.png'},
        {'name': 'Шляпа Summer', 'price': 1200, 'code': 'HAT2', 'photo': 'фотки/hat2.png'},
        {'name': 'Бейсболка Sport', 'price': 650, 'code': 'HAT3', 'photo': 'фотки/hat3.png'},
        {'name': 'Шапка Winter', 'price': 1500, 'code': 'HAT4', 'photo': 'фотки/hat4.png'},
    ],
    'tshirts': [
        {'name': 'Футболка Basic', 'price': 1200, 'code': 'TS1', 'photo': 'фотки/ts1.png'},
        {'name': 'Футболка Comfort', 'price': 1400, 'code': 'TS2', 'photo': 'фотки/ts2.png'},
        {'name': 'Футболка Premium', 'price': 1800, 'code': 'TS3', 'photo': 'фотки/ts3.png'},
        {'name': 'Футболка Oversize', 'price': 1600, 'code': 'TS4', 'photo': 'фотки/ts4.png'},
    ],
    'polo': [
        {'name': 'Поло Classic', 'price': 2200, 'code': 'PL1', 'photo': 'фотки/pl1.png'},
        {'name': 'Поло Cotton', 'price': 2500, 'code': 'PL2', 'photo': 'фотки/pl2.png'},
        {'name': 'Поло Slim Fit', 'price': 2400, 'code': 'PL3', 'photo': 'фотки/pl3.png'},
    ],
    'bottoms': [
        {'name': 'Джинсы Skinny', 'price': 2600, 'code': 'BOT1', 'photo': 'фотки/bot1.png'},
        {'name': 'Джинсы Slim', 'price': 2500, 'code': 'BOT2', 'photo': 'фотки/bot2.png'},
        {'name': 'Шорты Cargo', 'price': 1800, 'code': 'BOT3', 'photo': 'фотки/bot3.png'},
        {'name': 'Брюки Casual', 'price': 2200, 'code': 'BOT4', 'photo': 'фотки/bot4.png'},
        {'name': 'Шорты Chino', 'price': 1600, 'code': 'BOT5', 'photo': 'фотки/bot5.png'},
    ],
    'accessories': [
        {'name': 'Ремень Leather', 'price': 1200, 'code': 'ACC1', 'photo': 'фотки/acc1.png'},
        {'name': 'Носки Comfort', 'price': 400, 'code': 'ACC2', 'photo': 'фотки/acc2.png'},
        {'name': 'Шарф Wool', 'price': 1800, 'code': 'ACC3', 'photo': 'фотки/acc3.png'},
        {'name': 'Перчатки Leather', 'price': 1600, 'code': 'ACC4', 'photo': 'фотки/acc4.png'},
        {'name': 'Очки Sun', 'price': 2200, 'code': 'ACC5', 'photo': 'фотки/acc5.png'},
        {'name': 'Браслет Metal', 'price': 900, 'code': 'ACC6', 'photo': 'фотки/acc6.png'},
    ],
}

main_menu = ReplyKeyboardMarkup(resize_keyboard=True)
main_menu.row(KeyboardButton('📦 Заказать товар'), KeyboardButton('📝 Индивидуальный заказ'))
main_menu.row(KeyboardButton('📋 История покупок'), KeyboardButton('Аккаунт'))
main_menu.row(KeyboardButton('Ассистент'), KeyboardButton('О нас'))
main_menu.row(KeyboardButton('📞 Поддержка'), KeyboardButton('Контакты'))


def build_category_keyboard():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(
        InlineKeyboardButton('Головные уборы', callback_data='category:headwear'),
        InlineKeyboardButton('Футболки', callback_data='category:tshirts'),
    )
    keyboard.add(
        InlineKeyboardButton('Поло', callback_data='category:polo'),
        InlineKeyboardButton('Низ', callback_data='category:bottoms'),
    )
    keyboard.add(InlineKeyboardButton('Аксессуары', callback_data='category:accessories'))
    return keyboard





def build_payment_method_keyboard():
    keyboard = InlineKeyboardMarkup()
    for method_key, method_data in PAYMENT_METHODS.items():
        keyboard.add(InlineKeyboardButton(
            f"{method_data['name']}\n{method_data['desc']}", 
            callback_data=f'payment_method:{method_key}'
        ))
    return keyboard


def get_catalog_description():
    lines = []
    for category_name, items in products.items():
        lines.append(f"{category_name.title()}:")
        for item in items:
            lines.append(f"- {item['name']} (Артикул: {item['code']}, Цена: {item['price']} ₽)")
    return '\n'.join(lines)


def load_json_file(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def save_json_file(path, data):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log_debug(f'Error saving {path}: {str(e)[:50]}')


def get_bot_username():
    global _bot_username_cache
    if _bot_username_cache is None:
        _bot_username_cache = bot.get_me().username
    return _bot_username_cache


def sanitize_text(text, max_len):
    if not text:
        return ''
    text = text.strip()
    if len(text) > max_len:
        text = text[:max_len]
    return text


def escape_html(text):
    if text is None:
        return '—'
    return html.escape(str(text))


def save_pending_ref(user_id, code):
    data = load_json_file(PENDING_REFS_FILE, {})
    data[str(user_id)] = code
    save_json_file(PENDING_REFS_FILE, data)


def pop_pending_ref(user_id):
    data = load_json_file(PENDING_REFS_FILE, {})
    code = data.pop(str(user_id), None)
    save_json_file(PENDING_REFS_FILE, data)
    return code


def get_pending_ref(user_id):
    return load_json_file(PENDING_REFS_FILE, {}).get(str(user_id))


def is_user_in_pending_flow(chat_id):
    return (
        chat_id in pending_product_selection
        or chat_id in pending_payment_method
        or pending_checkout.get(chat_id)
        or chat_id in pending_custom_payment
        or chat_id in pending_customer_replies
        or chat_id in pending_customer_conversation
    )


def cancel_pending_flows(chat_id):
    pending_product_selection.pop(chat_id, None)
    pending_payment_method.pop(chat_id, None)
    pending_checkout.pop(chat_id, None)
    pending_custom_payment.pop(chat_id, None)
    pending_assistant.pop(chat_id, None)
    pending_customer_replies.pop(chat_id, None)
    pending_customer_support.pop(chat_id, None)
    pending_customer_conversation.pop(chat_id, None)


def format_user_display(username, full_name, user_id):
    if username:
        return f'@{username} (ID: {user_id})'
    if full_name:
        return f'{full_name} (ID: {user_id})'
    return f'ID: {user_id}'


def load_accounts():
    return load_json_file(ACCOUNTS_FILE, {})


def save_accounts(accounts):
    save_json_file(ACCOUNTS_FILE, accounts)


def generate_referral_code():
    return REFERRAL_PREFIX + secrets.token_hex(4)


def generate_coupon_code():
    return 'TWINS-' + secrets.token_hex(3).upper()


def create_coupon(percent, reason):
    return {
        'code': generate_coupon_code(),
        'percent': percent,
        'used': False,
        'reason': reason,
        'created_at': datetime.utcnow().isoformat() + 'Z',
    }


def apply_coupon_to_order(user_id, price, coupon_code):
    """Применить купон к заказу и рассчитать скидку"""
    accounts = load_accounts()
    account = accounts.get(str(user_id))
    
    if not account:
        return None, 'Аккаунт не найден'
    
    # Найти неиспользованный купон
    coupon = None
    for c in account.get('coupons', []):
        if c['code'].lower() == coupon_code.lower() and not c.get('used'):
            coupon = c
            break
    
    if not coupon:
        return None, 'Купон не найден или уже использован'
    
    # Рассчитать скидку
    original_price = price if isinstance(price, (int, float)) else 0
    discount = int(original_price * coupon['percent'] / 100)
    final_price = original_price - discount
    
    # Отметить купон как использованный
    for idx, c in enumerate(account['coupons']):
        if c['code'] == coupon['code']:
            c['used'] = True
            c['used_at'] = datetime.utcnow().isoformat() + 'Z'
            break
    
    save_accounts(accounts)
    
    return {
        'code': coupon['code'],
        'percent': coupon['percent'],
        'discount_amount': discount,
        'final_price': final_price,
    }, None


def get_user_account(user_id):
    accounts = load_accounts()
    return accounts.get(str(user_id))


def find_account_by_referral_code(code):
    if not code or not code.startswith(REFERRAL_PREFIX):
        return None
    code = code.strip().lower()
    accounts = load_accounts()
    for uid, acc in accounts.items():
        if acc.get('referral_code', '').lower() == code:
            return uid, acc
    return None


def get_referral_link(referral_code):
    username = get_bot_username()
    return f'https://t.me/{username}?start={referral_code}'


def register_account(user_id, username=None, full_name=None, referred_by_code=None):
    accounts = load_accounts()
    uid = str(user_id)
    if uid in accounts:
        return accounts[uid], False

    referral_code = generate_referral_code()
    while any(a.get('referral_code') == referral_code for a in accounts.values()):
        referral_code = generate_referral_code()

    account = {
        'user_id': user_id,
        'username': username,
        'full_name': full_name,
        'referral_code': referral_code,
        'referred_by': None,
        'referrals_count': 0,
        'coupons': [],
        'created_at': datetime.utcnow().isoformat() + 'Z',
    }

    if referred_by_code:
        found = find_account_by_referral_code(referred_by_code)
        if found:
            referrer_uid, _ = found
            if int(referrer_uid) != int(user_id):
                accounts = load_accounts()
                referrer_acc = accounts.get(referrer_uid)
                if referrer_acc:
                    account['referred_by'] = referrer_acc['referral_code']
                    referrer_acc['referrals_count'] = referrer_acc.get('referrals_count', 0) + 1
                    referrer_acc['coupons'].append(
                        create_coupon(
                            REFERRAL_DISCOUNT_PERCENT,
                            f'Приглашение друга (ID {user_id})',
                        )
                    )
                    account['coupons'].append(
                        create_coupon(
                            NEW_USER_REFERRAL_BONUS_PERCENT,
                            'Бонус за переход по реферальной ссылке',
                        )
                    )
                    accounts[referrer_uid] = referrer_acc

    if not account['coupons']:
        account['coupons'].append(
            create_coupon(NEW_USER_REFERRAL_BONUS_PERCENT, 'Бонус за регистрацию')
        )

    accounts[uid] = account
    save_accounts(accounts)
    return account, True


def apply_pending_referral(user_id, ref_code=None):
    code = ref_code or pending_referral_signup.pop(user_id, None) or pop_pending_ref(user_id)
    if not code:
        return False
    account = get_user_account(user_id)
    if not account or account.get('referred_by'):
        return False
    found = find_account_by_referral_code(code)
    if not found:
        return False
    referrer_uid, referrer_acc = found
    if int(referrer_uid) == int(user_id):
        return False
    accounts = load_accounts()
    uid = str(user_id)
    account = accounts.get(uid)
    referrer_acc = accounts.get(referrer_uid)
    if not account or not referrer_acc:
        return False
    account['referred_by'] = referrer_acc['referral_code']
    referrer_acc['referrals_count'] = referrer_acc.get('referrals_count', 0) + 1
    referrer_acc['coupons'].append(
        create_coupon(REFERRAL_DISCOUNT_PERCENT, f'Приглашение друга (ID {user_id})')
    )
    account['coupons'].append(
        create_coupon(NEW_USER_REFERRAL_BONUS_PERCENT, 'Бонус за переход по реферальной ссылке')
    )
    accounts[referrer_uid] = referrer_acc
    accounts[uid] = account
    save_accounts(accounts)
    pop_pending_ref(user_id)
    return True


def format_account_message(account):
    active_coupons = [c for c in account.get('coupons', []) if not c.get('used')]
    lines = [
        '<b>👤 Ваш аккаунт Twins Shop</b>',
        f"Имя: {account.get('full_name') or '—'}",
        f"Приглашено друзей: {account.get('referrals_count', 0)}",
        '',
        '<b>🔗 Реферальная ссылка</b>',
        f"<code>{get_referral_link(account['referral_code'])}</code>",
        '',
        '<b>🎁 Бонусы за реферралов:</b>',
        '• За регистрацию друга: 5% купон',
        '• Когда друг купит вещь и её заберет: 5% купон',
        '',
        'Поделитесь ссылкой с друзьями и получайте купоны! 😊',
        ''
        '<b>🎟 Ваши купоны</b>',
    ]
    if not active_coupons:
        lines.append('Пока нет активных купонов.')
    else:
        for coupon in active_coupons:
            lines.append(
                f"• <code>{coupon['code']}</code> — скидка {coupon['percent']}% ({coupon.get('reason', '')})"
            )
    return '\n'.join(lines)


def build_account_keyboard(has_account):
    keyboard = InlineKeyboardMarkup()
    if not has_account:
        keyboard.add(InlineKeyboardButton('Создать аккаунт', callback_data='account:create'))
    else:
        keyboard.add(InlineKeyboardButton('Обновить данные', callback_data='account:refresh'))
    return keyboard


def parse_start_referral(message):
    if not message.text:
        return None
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        return None
    arg = parts[1].strip()
    if re.fullmatch(r'ref_[0-9a-f]{8}', arg, re.IGNORECASE):
        return arg.lower()
    return None


def find_item_with_category(code):
    code = code.lower().strip()
    for cat_key, category in products.items():
        for item in category:
            if item['code'].lower() == code:
                return item, cat_key
    return None, None


def start_catalog_order_flow(chat_id, item, category=None):
    if chat_id in pending_product_selection:
        cancel_pending_flows(chat_id)
    pending_product_selection[chat_id] = {
        'item': item,
        'category': category,
        'step': 'await_size_photo',
        'flow': 'catalog',
    }
    cat_label = CATEGORY_LABELS.get(category, '') if category else ''
    extra = f'\nКатегория: {cat_label}' if cat_label else ''
    bot.send_message(
        chat_id,
        f'📦 <b>{item["name"]}</b>\n'
        f'💰 {item["price"]} ₽{extra}\n\n'
        'Отправьте <b>фото</b>, на котором виден размер товара (бирка, этикетка или наглядный пример).',
    )


def save_catalog_order(message, info):
    try:
        item = info.get('item')
        user = message.from_user
        order = {
            'order_id': len(get_order_list_raw()) + 1,
            'type': 'catalog',
            'user_id': message.chat.id,
            'username': user.username,
            'full_name': user.full_name,
            'user_display': format_user_display(user.username, user.full_name, message.chat.id),
            'item_code': item['code'] if item else 'CATALOG_CUSTOM',
            'item_name': item['name'] if item else 'Товар из фото',
            'category': info.get('category') or 'custom',
            'price': item['price'] if item else 0,
            'coupon': info.get('coupon'),
            'size': info.get('size'),
            'height': info.get('height'),
            'weight': info.get('weight'),
            'comments': info.get('comments'),
            'contact': info.get('contact'),
            'size_photo_id': info.get('size_photo_id'),
            'payment_photo_id': info.get('payment_photo_id'),
            'created_at': datetime.utcnow().isoformat() + 'Z',
            'status': 'Ожидает ответа администратора',
        }
        orders = get_order_list_raw()
        orders.append(order)
        save_json_file(ORDERS_FILE, orders)
        return order
    except Exception as e:
        log_debug(f'Error in save_catalog_order: {str(e)[:100]}')
        return None


def save_custom_catalog_order(message, info):
    try:
        user = message.from_user
        order = {
            'order_id': len(get_order_list_raw()) + 1,
            'type': 'catalog_custom',
            'user_id': message.chat.id,
            'username': user.username,
            'full_name': user.full_name,
            'user_display': format_user_display(user.username, user.full_name, message.chat.id),
            'product_description': 'Пользовательское фото товара',
            'price': None,
            'coupon': info.get('coupon'),
            'size': info.get('size'),
            'color': info.get('color'),
            'height': info.get('height'),
            'weight': info.get('weight'),
            'comments': info.get('comments'),
            'contact': info.get('contact'),
            'product_photo_id': info.get('size_photo_id'),
            'payment_info': None,
            'payment_photo_id': info.get('payment_photo_id'),
            'created_at': datetime.utcnow().isoformat() + 'Z',
            'status': 'Ожидает ответа администратора',
        }
        orders = get_order_list_raw()
        orders.append(order)
        save_json_file(ORDERS_FILE, orders)
        return order
    except Exception as e:
        log_debug(f'Error in save_custom_catalog_order: {str(e)[:100]}')
        return None


def notify_admins_catalog_order(order):
    if not ADMIN_IDS:
        return
    try:
        username_line = f'<b>Telegram:</b> @{escape_html(order["username"])}\n' if order.get('username') else ''
        if order.get('type') == 'catalog_custom':
            title = f'<b>📦 Новый заказ по фото #{order["order_id"]}</b>\n\n'
            product_line = f'<b>Описание:</b> {escape_html(order.get("product_description"))}\n'
        else:
            title = f'<b>📦 Новый заказ из каталога #{order["order_id"]}</b>\n\n'
            product_line = (
                f'<b>Товар:</b> {escape_html(order.get("item_name"))}\n'
                f'<b>Артикул:</b> {escape_html(order.get("item_code"))}\n'
                f'<b>Категория:</b> {escape_html(CATEGORY_LABELS.get(order.get("category"), order.get("category"))) }\n'
            )
        text = (
            f'{title}'
            f'{product_line}'
            f'<b>Размер:</b> {escape_html(order.get("size"))}\n'
            f'<b>Рост:</b> {escape_html(order.get("height"))}\n'
            f'<b>Вес:</b> {escape_html(order.get("weight"))}\n'
        )
        if order.get('type') == 'catalog_custom':
            text += f'<b>Цвет / Характеристики:</b> {escape_html(order.get("color"))}\n'
        
        text += f'<b>Комментарий:</b> {escape_html(order.get("comments"))}\n'
        
        # Добавляем информацию о купоне
        coupon = order.get('coupon')
        if coupon:
            original_price = order.get('price', 0)
            text += (
                f'<b>💰 Купон:</b> <code>{coupon["code"]}</code> ({coupon["percent"]}%)\n'
                f'<b>Оригинальная цена:</b> {original_price} ₽\n'
                f'<b>Скидка:</b> {coupon["discount_amount"]} ₽\n'
                f'<b>К оплате:</b> {coupon["final_price"]} ₽\n'
            )
        else:
            text += f'<b>Цена:</b> {order.get("price", "?")}\n'
        
        text += (
            f'<b>Контакт:</b> {escape_html(order.get("contact"))}\n'
            '\n'
            f'<b>Покупатель:</b> {escape_html(order["user_display"]) }\n'
            f'{username_line}'
            f'<b>Статус:</b> {escape_html(order.get("status"))}'
        )
        for admin_id in ADMIN_IDS:
            try:
                # Создаем кнопку для ответа заказчику
                keyboard = InlineKeyboardMarkup()
                keyboard.add(InlineKeyboardButton(
                    f'💬 Ответить заказчику', 
                    callback_data=f'admin_reply:{order["order_id"]}:{order["user_id"]}'
                ))
                
                bot.send_message(admin_id, text, reply_markup=keyboard)
                if order.get('product_photo_id'):
                    try:
                        bot.send_photo(admin_id, order['product_photo_id'], caption='Фото товара')
                    except:
                        pass
                elif order.get('size_photo_id'):
                    try:
                        bot.send_photo(admin_id, order['size_photo_id'], caption='Фото товара')
                    except:
                        pass
                if order.get('payment_photo_id'):
                    try:
                        bot.send_photo(admin_id, order['payment_photo_id'], caption='Скриншот оплаты')
                    except:
                        pass
            except Exception as e:
                log_debug(f'Error notifying admin {admin_id}: {str(e)[:50]}')
    except Exception as e:
        log_debug(f'Error in notify_admins_catalog_order: {str(e)[:100]}')


def get_user_cart(chat_id):
    carts = load_json_file(CARTS_FILE, {})
    return carts.get(str(chat_id), [])


def save_user_cart(chat_id, cart):
    carts = load_json_file(CARTS_FILE, {})
    carts[str(chat_id)] = cart
    save_json_file(CARTS_FILE, carts)


def clear_user_cart(chat_id):
    carts = load_json_file(CARTS_FILE, {})
    carts.pop(str(chat_id), None)
    save_json_file(CARTS_FILE, carts)


def add_item_to_cart(chat_id, item):
    cart = get_user_cart(chat_id)
    for cart_item in cart:
        if cart_item['code'] == item['code']:
            cart_item['quantity'] += 1
            save_user_cart(chat_id, cart)
            return cart
    cart.append({
        'name': item['name'],
        'price': item['price'],
        'code': item['code'],
        'quantity': 1,
    })
    save_user_cart(chat_id, cart)
    return cart


def get_cart_total(cart):
    return sum(item['price'] * item['quantity'] for item in cart)


def format_cart_text(cart):
    if not cart:
        return 'Ваша корзина пуста.'
    lines = ['Ваша корзина:']
    for item in cart:
        lines.append(f"{item['name']} (Артикул: {item['code']}) — {item['quantity']} × {item['price']} ₽")
    total = get_cart_total(cart)
    lines.append(f'Итого: {total} ₽')
    return '\n'.join(lines)


def build_cart_keyboard():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton('Оформить заказ', callback_data='checkout'))
    keyboard.add(InlineKeyboardButton('Очистить корзину', callback_data='clearcart'))
    keyboard.add(InlineKeyboardButton('Главное меню', callback_data='main_menu'))
    return keyboard


def get_cart_keyboard():
    return build_cart_keyboard()


def get_order_list():
    return load_json_file(ORDERS_FILE, [])


def add_order(chat_id, contact, username=None, full_name=None):
    orders = get_order_list()
    cart = get_user_cart(chat_id)
    order = {
        'order_id': len(orders) + 1,
        'user_id': chat_id,
        'username': username,
        'full_name': full_name,
        'contact': contact,
        'items': cart,
        'total': get_cart_total(cart),
        'created_at': datetime.utcnow().isoformat() + 'Z',
    }
    orders.append(order)
    save_json_file(ORDERS_FILE, orders)
    clear_user_cart(chat_id)
    return order


def format_orders_for_admin(orders):
    if not orders:
        return 'Заказы отсутствуют.'
    lines = []
    for order in orders:
        created = order.get('created_at') or order.get('date') or '—'
        lines.append(f"Заказ #{order['order_id']} от {created}")
        if order.get('type') == 'catalog':
            lines.append(f"Тип: каталог")
            lines.append(f"Товар: {order.get('item_name')} ({order.get('item_code')})")
            lines.append(f"Размер: {order.get('size', '—')}")
            lines.append(f"Комментарий: {order.get('comments', '—')}")
            lines.append(
                f"Покупатель: {order.get('user_display') or order.get('username') or order.get('full_name') or order['user_id']}"
            )
            lines.append(f"Сумма: {order.get('price', '—')} ₽")
        elif order.get('type') == 'catalog_custom':
            lines.append(f"Тип: по фото")
            lines.append(f"Описание: {order.get('product_description', '—')}")
            lines.append(f"Размер: {order.get('size', '—')}")
            lines.append(f"Комментарий: {order.get('comments', '—')}")
            lines.append(
                f"Покупатель: {order.get('user_display') or order.get('username') or order.get('full_name') or order['user_id']}"
            )
            lines.append('Сумма: —')
        else:
            lines.append(f"Пользователь: {order.get('username') or order.get('full_name') or order['user_id']}")
            lines.append(f"Контакт: {order.get('contact', '—')}")
            if order.get('payment_info'):
                lines.append('Способ оплаты: Оплата по карте')
                lines.append(f"Данные: {order['payment_info']}")
            for item in order.get('items', []):
                qty = item.get('quantity', 1)
                lines.append(f"- {item['name']} × {qty} = {item['price'] * qty} ₽")
            lines.append(f"Итого: {order.get('total', '—')} ₽")
        if order.get('status'):
            lines.append(f"Статус: {order['status']}")
        lines.append('---')
    return '\n'.join(lines)


def is_admin(user_id):
    return int(user_id) in ADMIN_IDS


def build_admin_keyboard():
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton('Показать заказы', callback_data='admin:show_orders'))
    keyboard.add(InlineKeyboardButton('Завершить заказ', callback_data='admin:complete_order'))
    keyboard.add(InlineKeyboardButton('Очистить заказы', callback_data='admin:clear_orders'))
    return keyboard


def build_product_actions(item):
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton('⬅️ Назад', callback_data='back:catalog'))
    return keyboard


def find_item_by_code(code):
    code = code.lower().strip()
    for category in products.values():
        for item in category:
            if item['code'].lower() == code:
                return item
    return None


def get_product_by_code(category, code):
    return next((item for item in products.get(category, []) if item['code'] == code), None)


def send_cart_message(chat_id):
    cart = get_user_cart(chat_id)
    text = format_cart_text(cart)
    keyboard = build_cart_keyboard()
    bot.send_message(chat_id, text, reply_markup=keyboard)


def show_purchase_history(chat_id):
    """Показать историю покупок пользователя"""
    all_orders = get_order_list_raw()
    user_orders = [order for order in all_orders if order.get('user_id') == chat_id]
    
    if not user_orders:
        bot.send_message(
            chat_id,
            '📋 <b>Ваша история покупок пуста</b>\n\n'
            'У вас ещё нет заказов. Начните с каталога или индивидуального заказа!',
            reply_markup=main_menu,
        )
        return
    
    # Сортируем по дате (новые первыми)
    user_orders.sort(key=lambda x: x.get('created_at', ''), reverse=True)
    
    text = '📋 <b>Ваша история покупок</b>\n\n'
    for idx, order in enumerate(user_orders, 1):
        status = order.get('status', 'Неизвестно')
        price = order.get('price', '—')
        order_type = 'Каталог' if order.get('type') != 'catalog_custom' else 'Индивид. заказ'
        
        if order.get('item_name'):
            item_info = f"{order['item_name']}"
        else:
            item_info = order.get('product_description', 'Товар')
        
        text += (
            f'{idx}. <b>Заказ #{order["order_id"]}</b>\n'
            f'   Тип: {order_type}\n'
            f'   Товар: {escape_html(item_info)}\n'
            f'   Цена: {price} ₽\n'
            f'   Статус: {escape_html(status)}\n\n'
        )
    
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(KeyboardButton('Главное меню'))
    
    bot.send_message(chat_id, text, reply_markup=keyboard)


def notify_admins(order):
    if not ADMIN_IDS:
        return
    text = (
        f"Новый заказ #{order['order_id']}\n"
        f"Пользователь: {order.get('username') or order.get('full_name') or order['user_id']}\n"
        f"Контакт: {order['contact']}\n"
        f"Итого: {order['total']} ₽"
    )
    if order.get('payment_info'):
        text += f"\nСпособ оплаты: Оплата по карте\nДанные карты: {order['payment_info']}"
    for admin_id in ADMIN_IDS:
        if order.get('payment_photo_id'):
            bot.send_photo(admin_id, order['payment_photo_id'], caption=text)
        else:
            bot.send_message(admin_id, text)


def get_order_list_raw():
    return load_json_file(ORDERS_FILE, [])


def clear_orders():
    save_json_file(ORDERS_FILE, [])


def get_product_query(query: str):
    query = query.lower().strip()
    for category in products.values():
        for item in category:
            name = item['name'].lower()
            code = item['code'].lower()
            if query == name or query in name or name in query or query == code or query in code:
                return item
    return None


def get_order_button():
    return InlineKeyboardMarkup().add(InlineKeyboardButton('Админ-панель', callback_data='admin:show_orders'))


def add_payment_request(chat_id, item, payment_info, photo_file_id=None, username=None, full_name=None):
    orders = get_order_list()
    order = {
        'order_id': len(orders) + 1,
        'user_id': chat_id,
        'username': username,
        'full_name': full_name,
        'contact': 'Оплата по карте',
        'items': [item],
        'total': item['price'],
        'created_at': datetime.utcnow().isoformat() + 'Z',
        'payment_info': payment_info,
        'payment_photo_id': photo_file_id,
        'status': 'Ожидает подтверждения администратора',
    }
    orders.append(order)
    save_json_file(ORDERS_FILE, orders)
    return order


def create_direct_order(chat_id, item, contact, username=None, full_name=None):
    orders = get_order_list()
    order = {
        'order_id': len(orders) + 1,
        'user_id': chat_id,
        'username': username,
        'full_name': full_name,
        'contact': contact,
        'items': [item],
        'total': item['price'],
        'created_at': datetime.utcnow().isoformat() + 'Z',
        'status': 'Прямой заказ без корзины',
    }
    orders.append(order)
    save_json_file(ORDERS_FILE, orders)
    return order


def checkout_user(chat_id, contact, username=None, full_name=None):
    order = add_order(chat_id, contact, username=username, full_name=full_name)
    notify_admins(order)
    return order


def clear_cart_keyboard():
    return build_cart_keyboard()


def read_user_cart(chat_id):
    return get_user_cart(chat_id)


def product_buttons(item):
    return build_product_actions(item)


def add_cart_from_code(chat_id, code):
    item = find_item_by_code(code)
    if item:
        return add_item_to_cart(chat_id, item)
    return None


def clear_cart(chat_id):
    clear_user_cart(chat_id)
    lines = []
    for category_name, items in products.items():
        lines.append(f"{category_name.title()}: ")
        for item in items:
            lines.append(f"- {item['name']} (Артикул: {item['code']}, Цена: {item['price']} ₽)")
    return '\n'.join(lines)


def get_ai_system_prompt():
    return (
        'Ты — ассистент Twins Shop, профессиональный и точный помощник магазина одежды Twins. '
        'Отвечай на русском языке чётко и по существу. '
        'Используй только ассортимент товара, указанный ниже, и не выдумывай товары или цены. '
        'Если клиент спрашивает про доставку, оплату или возврат — отвечай на основе стандартных условий магазина. '
        'Если не знаешь точный ответ, скажи, что уточнишь у менеджера, вместо того чтобы придумывать. '
        'Предлагай оформить заказ через фото товара, размер и комментарий. '
        'Не упоминай внешние источники и не представляйся человеком.'
    )


def build_ai_messages(query: str):
    system_prompt = get_ai_system_prompt()
    catalog = get_catalog_description()
    return [
        {'role': 'system', 'content': f"{system_prompt}\n\nДоступные товары в каталоге:\n{catalog}"},
        {'role': 'user', 'content': query},
    ]


def ask_google_ai_assistant(query: str):
    if not GOOGLE_API_KEY:
        return None
    system_prompt = get_ai_system_prompt()
    catalog = get_catalog_description()
    prompt_text = (
        f"{system_prompt}\n\nДоступные товары в каталоге:\n{catalog}\n\nВопрос клиента: {query}")
    payload = json.dumps({
        'prompt': {'text': prompt_text},
        'temperature': 0.3,
        'maxOutputTokens': 500,
    }).encode('utf-8')
    url = f'https://generativelanguage.googleapis.com/v1beta2/{GOOGLE_AI_MODEL}:generate?key={GOOGLE_API_KEY}'
    try:
        request = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        return result['candidates'][0]['output'].strip()
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode('utf-8', errors='ignore')
        except Exception:
            body = ''
        if e.code == 404:
            return (
                'Ошибка ИИ: Google Generative AI не найден. Проверьте ключ GOOGLE_API_KEY и ' 
                'включена ли служба Generative Language API в Google Cloud.'
            )
        return f'Ошибка Google AI {e.code}: {body or "пустой ответ"}'
    except Exception as e:
        return (
            'Ошибка при обращении к Google AI. Убедитесь, что GOOGLE_API_KEY действителен ' 
            'и что API Generative Language включён в Google Cloud.\n' 
            f'({e})'
        )


def ask_ai_assistant(query: str):
    if OPENAI_API_KEY:
        if openai is None:
            return (
                'Ошибка ИИ: пакет openai не установлен. Установите openai в среде выполнения и перезапустите бота.'
            )
        try:
            if hasattr(openai, 'chat') and hasattr(openai.chat, 'completions'):
                response = openai.chat.completions.create(
                    model='gpt-3.5-turbo',
                    messages=build_ai_messages(query),
                    temperature=0.3,
                    max_tokens=500,
                )
                return response.choices[0].message.content.strip()
            response = openai.ChatCompletion.create(
                model='gpt-3.5-turbo',
                messages=build_ai_messages(query),
                temperature=0.3,
                max_tokens=500,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f'Ошибка при обращении к OpenAI: {e}'
    if GOOGLE_API_KEY:
        return ask_google_ai_assistant(query)
    return None


@bot.message_handler(commands=['start', 'help'])
def cmd_start(message):
    user_id = message.from_user.id
    ref_code = parse_start_referral(message)
    account = get_user_account(user_id)

    if ref_code and not account:
        pending_referral_signup[user_id] = ref_code
        save_pending_ref(user_id, ref_code)

    welcome = 'Привет! Я бот магазина одежды Twins Shop. Выберите действие ниже.'
    if ref_code and not account:
        welcome += (
            '\n\n🎁 Вы перешли по реферальной ссылке. '
            'Создайте аккаунт в разделе «Аккаунт», чтобы получить купон на скидку.'
        )
    elif ref_code and account and not account.get('referred_by'):
        if apply_pending_referral(user_id, ref_code):
            welcome += '\n\n🎁 Реферальный бонус применён — проверьте купоны в разделе «Аккаунт».'
        else:
            welcome += '\n\n⚠️ Реферальная ссылка недействительна или уже была использована.'

    cancel_pending_flows(message.chat.id)
    bot.send_message(message.chat.id, welcome, reply_markup=main_menu)


def cancel_flow_if_active(chat_id):
    if is_user_in_pending_flow(chat_id):
        cancel_pending_flows(chat_id)
        bot.send_message(chat_id, 'Оформление отменено.')
        return True
    return False


@bot.message_handler(func=lambda message: message.text == 'Аккаунт')
def account_menu(message):
    cancel_flow_if_active(message.chat.id)
    account = get_user_account(message.from_user.id)
    if account:
        account['username'] = message.from_user.username
        account['full_name'] = message.from_user.full_name
        accounts = load_accounts()
        accounts[str(message.from_user.id)] = account
        save_accounts(accounts)
        bot.send_message(
            message.chat.id,
            format_account_message(account),
            reply_markup=build_account_keyboard(True),
        )
        return
    bot.send_message(
        message.chat.id,
        'У вас ещё нет аккаунта. Создайте его, чтобы получать реферальные ссылки и купоны на скидку.',
        reply_markup=build_account_keyboard(False),
    )


@bot.callback_query_handler(func=lambda call: call.data == 'account:create')
def account_create_callback(call):
    user = call.from_user
    ref_code = pending_referral_signup.get(user.id) or get_pending_ref(user.id)
    account, created = register_account(
        user.id,
        username=user.username,
        full_name=user.full_name,
        referred_by_code=ref_code,
    )
    pending_referral_signup.pop(user.id, None)
    pop_pending_ref(user.id)
    bot.answer_callback_query(call.id, 'Аккаунт создан!' if created else 'Аккаунт уже есть')
    if created and ref_code and account.get('referred_by'):
        bot.send_message(
            call.from_user.id,
            '🎉 Аккаунт создан! Вам и вашему другу начислены купоны на скидку.',
        )
    bot.send_message(
        call.from_user.id,
        format_account_message(account),
        reply_markup=build_account_keyboard(True),
    )


@bot.callback_query_handler(func=lambda call: call.data == 'account:refresh')
def account_refresh_callback(call):
    account = get_user_account(call.from_user.id)
    if not account:
        bot.answer_callback_query(call.id, 'Сначала создайте аккаунт.')
        return
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.from_user.id,
        format_account_message(account),
        reply_markup=build_account_keyboard(True),
    )


@bot.message_handler(func=lambda message: message.text in ('📦 Заказать товар', 'Заказать товар'))
def show_catalog(message):
    cancel_flow_if_active(message.chat.id)
    chat_id = message.chat.id
    # Отмечаем, что это каталог товаров
    pending_product_selection[chat_id] = {'flow': 'catalog_selection'}
    bot.send_message(
        chat_id,
        '📦 <b>Выберите отдел товара:</b>',
        reply_markup=build_category_keyboard(),
    )


@bot.message_handler(func=lambda message: message.text in ('📝 Индивидуальный заказ', 'Индивидуальный заказ'))
def show_custom_order(message):
    """Индивидуальный заказ - выбор категории"""
    cancel_flow_if_active(message.chat.id)
    chat_id = message.chat.id
    # Отмечаем, что это индивидуальный заказ
    pending_product_selection[chat_id] = {'flow': 'custom_selection'}
    bot.send_message(
        chat_id,
        '📝 <b>Выберите категорию товара:</b>',
        reply_markup=build_category_keyboard(),
    )


@bot.message_handler(commands=['catalog'])
def catalog_command(message):
    show_catalog(message)


@bot.message_handler(commands=['account'])
def account_command(message):
    account_menu(message)


@bot.message_handler(func=lambda message: message.text == 'О нас')
def about_store(message):
    cancel_flow_if_active(message.chat.id)
    about_text = (
        '<b>👕 Добро пожаловать в Twin\'uz! 👕</b>\n\n'
        '✨ <b>Кто мы?</b>\n'
        'Мы молодой и динамичный магазин, специализирующийся на качественной и стильной одежде. '
        'Наша миссия - сделать моду доступной для каждого.\n\n'
        
        '🎯 <b>Почему выбирают нас?</b>\n'
        '✓ Качественный товар от проверенных поставщиков\n'
        '✓ Честные цены и постоянные скидки\n'
        '✓ Быстрая обработка заказов\n'
        '✓ Индивидуальный подход к каждому клиенту\n'
        '✓ Уникальные товары на заказ\n\n'
        
        '📦 <b>Как мы работаем?</b>\n'
        '1️⃣ Выбери отдел товаров (головной убор, футболки и т.д.)\n'
        '2️⃣ Отправь фото товара\n'
        '3️⃣ Укажи размер, цвет и пожелания\n'
        '4️⃣ Соверши оплату\n'
        '5️⃣ Получи товар в кратчайшие сроки\n\n'
        
        '💪 <b>Наши преимущества:</b>\n'
        '• Более 1000+ клиентов уже оценили наш сервис\n'
        '• Поддержка 24/7 от администратора\n'
        '• Полный контроль над вашим заказом\n'
        '• 100% гарантия качества\n\n'
        
        '🚀 Спасибо что выбрали Twin\'uz!'
    )
    bot.send_message(message.chat.id, about_text)


@bot.message_handler(func=lambda message: message.text == 'Контакты')
def contacts(message):
    cancel_flow_if_active(message.chat.id)
    contact_text = (
        '<b>📞 Контакты</b>\n\n'
        '<b>👤 Владелец:</b> @twinstoreuz\n\n'
        '<b>🐛 Ошибки/Баги в боте:</b> @YouWillSupportMe\n\n'
        'Спасибо что используете наш сервис! 😊'
    )
    bot.send_message(message.chat.id, contact_text)


@bot.message_handler(func=lambda message: message.text == '📞 Поддержка')
def support_request(message):
    """Открытие чата поддержки"""
    cancel_flow_if_active(message.chat.id)
    chat_id = message.chat.id
    
    # Очищаем предыдущие состояния
    pending_product_selection.pop(chat_id, None)
    pending_payment_method.pop(chat_id, None)
    pending_checkout.pop(chat_id, None)
    
    msg_text = (
        f'<b>📞 Служба поддержки</b>\n\n'
        f'Напишите ваше сообщение администратору.\n'
        f'Укажите номер заказа, если вопрос касается конкретного заказа.\n\n'
        f'<i>Администратор ответит вам в ближайшее время.</i>'
    )
    
    pending_customer_support[chat_id] = {'step': 'await_message'}
    bot.send_message(chat_id, msg_text)


@bot.message_handler(func=lambda m: m.chat.id in pending_customer_support and pending_customer_support.get(m.chat.id, {}).get('step') == 'await_message' and m.text)
def customer_message_to_admins(message):
    """Отправка сообщения от клиента администраторам"""
    chat_id = message.chat.id
    user = message.from_user
    
    if chat_id not in pending_customer_support:
        return
    
    try:
        # Извлекаем номер заказа если указан
        text = message.text
        order_id = None
        if text.startswith('#'):
            parts = text.split(' ', 1)
            try:
                order_id = int(parts[0][1:])
                message_text = parts[1] if len(parts) > 1 else 'Вопрос к администратору'
            except:
                message_text = text
        else:
            message_text = text
        
        # Формируем сообщение для админов
        user_display = f"@{user.username}" if user.username else f"ID {chat_id}"
        
        admin_msg = (
            f'<b>💬 Сообщение от клиента</b>\n\n'
            f'<b>Клиент:</b> {escape_html(user_display)}\n'
            f'<b>Имя:</b> {escape_html(user.first_name or "Не указано")}\n'
        )
        
        if order_id:
            admin_msg += f'<b>Заказ:</b> #{order_id}\n'
        
        admin_msg += f'\n<b>Сообщение:</b>\n{escape_html(message_text)}'
        
        # Отправляем всем админам
        for admin_id in ADMIN_IDS:
            try:
                bot.send_message(admin_id, admin_msg)
            except Exception as e:
                log_debug(f'Error sending customer message to admin {admin_id}: {str(e)[:50]}')
        
        # Подтверждение клиенту
        pending_customer_support.pop(chat_id, None)
        bot.send_message(
            chat_id,
            '✅ <b>Спасибо!</b> Ваше сообщение отправлено администратору. '
            'Ответ придёт в ближайшее время.',
            reply_markup=main_menu
        )
    except Exception as e:
        log_debug(f'Error in customer_message_to_admins: {str(e)[:100]}')
        pending_customer_support.pop(chat_id, None)
        bot.send_message(chat_id, '❌ Ошибка при отправке сообщения. Попробуйте ещё раз.', reply_markup=main_menu)


@bot.message_handler(func=lambda message: message.text == '📋 История покупок')
def show_history(message):
    cancel_flow_if_active(message.chat.id)
    show_purchase_history(message.chat.id)


@bot.message_handler(commands=['cart'])
def show_cart_command(message):
    show_purchase_history(message.chat.id)


def ask_assistant_query(chat_id, query):
    if not (OPENAI_API_KEY or GOOGLE_API_KEY):
        bot.send_message(
            chat_id,
            'ИИ-ассистент не настроен. Добавьте OPENAI_API_KEY или GOOGLE_API_KEY в файл .env и перезапустите бота.',
        )
        return
    bot.send_chat_action(chat_id, 'typing')
    answer = ask_ai_assistant(query)
    bot.send_message(chat_id, answer)


@bot.message_handler(commands=['assistant'])
def assistant_command(message):
    if not (OPENAI_API_KEY or GOOGLE_API_KEY):
        bot.send_message(
            message.chat.id,
            'ИИ-ассистент не настроен. Добавьте OPENAI_API_KEY или GOOGLE_API_KEY в файл .env и перезапустите бота.',
        )
        return
    parts = (message.text or '').split(' ', 1)
    if len(parts) > 1 and parts[1].strip():
        ask_assistant_query(message.chat.id, parts[1].strip())
        return
    assistant_intro(message)


@bot.message_handler(func=lambda message: message.text == 'Ассистент')
def assistant_intro(message):
    cancel_flow_if_active(message.chat.id)
    if not (OPENAI_API_KEY or GOOGLE_API_KEY):
        bot.send_message(
            message.chat.id,
            'ИИ-ассистент не настроен. Добавьте OPENAI_API_KEY или GOOGLE_API_KEY в файл .env и перезапустите бота.',
        )
        return
    pending_assistant[message.chat.id] = True
    bot.send_message(
        message.chat.id,
        'Привет! 👋 Я — ассистент Twins Shop. Я отвечаю точно и по делу.\n'
        '• Найти нужный товар в каталоге\n'
        '• Узнать цены и артикулы\n'
        '• Помочь с выбором размера\n'
        '• Рассказать про доставку и оплату\n'
        '• Оформить заказ\n\n'
        'Можно задать вопрос прямо сейчас, просто напишите его. 😊',
    )


@bot.message_handler(func=lambda message: message.chat.id in pending_assistant and not is_user_in_pending_flow(message.chat.id))
def assistant_query_handler(message):
    query = (message.text or '').strip()
    if not query:
        bot.send_message(message.chat.id, 'Напишите, пожалуйста, ваш вопрос текстом.')
        return
    ask_assistant_query(message.chat.id, query)


@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if not is_admin(message.from_user.id):
        bot.send_message(message.chat.id, 'У вас нет прав администратора.')
        return
    bot.send_message(message.chat.id, 'Админ-панель магазина Twins:', reply_markup=build_admin_keyboard())


@bot.message_handler(commands=['exit_reply'])
def exit_reply_command(message):
    """Выход из режима ответа заказчику"""
    admin_id = message.from_user.id
    if admin_id in pending_admin_replies:
        reply_info = pending_admin_replies.pop(admin_id)
        customer_id = reply_info.get('customer_id')
        order_id = reply_info.get('order_id')
        
        # Уведомляем клиента что разговор завершен
        if customer_id and order_id:
            try:
                bot.send_message(
                    customer_id,
                    f'✅ <b>Разговор завершен</b>\n\n'
                    f'<b>Заказ:</b> #{order_id}\n\n'
                    f'Администратор завершил разговор. Если у вас остались вопросы, используйте кнопку 📞 Поддержка.',
                    reply_markup=main_menu
                )
            except:
                pass
            
            # Удаляем покупателя из режима активного диалога
            pending_customer_conversation.pop(customer_id, None)
        
        bot.send_message(admin_id, '✅ Режим переписки деактивирован. Клиент был уведомлен.')
    else:
        bot.send_message(admin_id, 'Вы не в режиме переписки.')


@bot.message_handler(commands=['exit_conversation'])
def exit_conversation_command(message):
    """Выход покупателя из режима разговора с админом"""
    customer_id = message.chat.id
    if customer_id in pending_customer_conversation:
        conversation = pending_customer_conversation.pop(customer_id)
        admin_id = conversation.get('admin_id')
        order_id = conversation.get('order_id')
        
        # Уведомляем админа что клиент вышел
        if admin_id and order_id:
            try:
                bot.send_message(
                    admin_id,
                    f'⚠️ <b>Покупатель завершил разговор</b>\n\n'
                    f'<b>Заказ:</b> #{order_id}\n'
                    f'<b>Покупатель:</b> ID {customer_id}'
                )
            except:
                pass
        
        bot.send_message(
            customer_id,
            '✅ <b>Вы вышли из разговора с администратором</b>\n\n'
            'Если вам нужна дополнительная помощь, используйте кнопку 📞 Поддержка.',
            reply_markup=main_menu
        )
    else:
        bot.send_message(
            customer_id,
            'Вы не в режиме разговора с администратором.',
            reply_markup=main_menu
        )


@bot.message_handler(func=lambda m: m.from_user.id in pending_admin_replies and m.text and pending_admin_replies.get(m.from_user.id, {}).get('step') == 'await_order_id_to_complete')
def admin_complete_order(message):
    """Завершение заказа админом"""
    admin_id = message.from_user.id
    
    try:
        order_id = int(message.text.strip())
    except ValueError:
        bot.send_message(admin_id, '❌ Пожалуйста, введите корректный номер заказа.')
        return
    
    try:
        orders = get_order_list_raw()
        order = next((o for o in orders if o.get('order_id') == order_id), None)
        
        if not order:
            bot.send_message(admin_id, f'❌ Заказ #{order_id} не найден.')
            pending_admin_replies.pop(admin_id, None)
            return
        
        # Обновляем статус заказа
        order['status'] = 'Завершен ✅'
        save_order(order)
        
        # Уведомляем клиента
        customer_id = order.get('user_id')
        if customer_id:
            try:
                bot.send_message(
                    customer_id,
                    f'✅ <b>Ваш заказ завершен!</b>\n\n'
                    f'<b>Заказ:</b> #{order_id}\n'
                    f'<b>Товар:</b> {escape_html(order.get("item_name", "Товар"))}\n'
                    f'<b>Статус:</b> Завершен ✅\n\n'
                    f'Спасибо за покупку! 🎉'
                )
            except:
                pass
        
        # Уведомляем админа
        pending_admin_replies.pop(admin_id, None)
        bot.send_message(
            admin_id,
            f'✅ <b>Заказ #{order_id} завершен!</b>\n\n'
            f'Клиент был уведомлен.'
        )
    except Exception as e:
        log_debug(f'Error in admin_complete_order: {str(e)[:100]}')
        pending_admin_replies.pop(admin_id, None)
        bot.send_message(admin_id, '❌ Ошибка при завершении заказа.')


@bot.message_handler(func=lambda m: m.from_user.id in pending_admin_replies and m.text)
def admin_message_to_customer(message):
    """Отправка сообщения админа заказчику"""
    admin_id = message.from_user.id
    
    if admin_id not in pending_admin_replies:
        return
    
    reply_info = pending_admin_replies[admin_id]
    if reply_info.get('step') == 'await_order_id_to_complete':
        return
    
    try:
        customer_id = reply_info['customer_id']
        order_id = reply_info['order_id']
        
        # Создаем клавиатуру с кнопкой завершения
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton('🛑 Завершить разговор', callback_data=f'end_conversation_customer:{order_id}:{customer_id}'))
        
        # Отправляем сообщение клиенту
        customer_message = (
            f'📩 <b>Сообщение от администратора</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n\n'
            f'<b>Сообщение:</b>\n{escape_html(message.text)}'
        )
        bot.send_message(customer_id, customer_message, reply_markup=keyboard)
        
        # Добавляем покупателя в режим активного диалога
        pending_customer_conversation[customer_id] = {
            'order_id': order_id,
            'admin_id': admin_id
        }
        
        # Подтверждение админу
        bot.send_message(admin_id, f'✅ Сообщение отправлено клиенту #{customer_id}')
        
    except Exception as e:
        log_debug(f'Error in admin_message_to_customer: {str(e)[:100]}')
        bot.send_message(admin_id, '❌ Ошибка при отправке сообщения. Попробуйте ещё раз.')


# ========== ОБРАБОТЧИКИ РАЗГОВОРА МЕЖДУ АДМИНОМ И ПОКУПАТЕЛЕМ ==========

@bot.message_handler(func=lambda m: m.chat.id in pending_customer_conversation and m.text and not m.text.startswith('/'))
def customer_message_to_admin(message):
    """Сообщение от покупателя к администратору"""
    customer_id = message.chat.id
    
    if customer_id not in pending_customer_conversation:
        return
    
    conversation = pending_customer_conversation[customer_id]
    admin_id = conversation['admin_id']
    order_id = conversation['order_id']
    
    try:
        # Создаем клавиатуру с кнопкой завершения для админа
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton('🛑 Завершить разговор', callback_data=f'end_conversation_admin:{order_id}:{customer_id}'))
        
        # Отправляем сообщение админу
        admin_message = (
            f'💬 <b>Сообщение от покупателя</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n'
            f'<b>Покупатель:</b> ID {customer_id}\n\n'
            f'<b>Сообщение:</b>\n{escape_html(message.text)}'
        )
        bot.send_message(admin_id, admin_message, reply_markup=keyboard)
        
        # Подтверждение покупателю
        bot.send_message(customer_id, '✅ Ваше сообщение доставлено администратору')
        
    except Exception as e:
        log_debug(f'Error in customer_message_to_admin: {str(e)[:100]}')
        bot.send_message(customer_id, '❌ Ошибка при отправке сообщения. Попробуйте ещё раз.')


@bot.message_handler(content_types=['photo'], func=lambda m: m.chat.id in pending_customer_conversation)
def customer_photo_to_admin(message):
    """Фото от покупателя к администратору"""
    customer_id = message.chat.id
    
    if customer_id not in pending_customer_conversation:
        return
    
    conversation = pending_customer_conversation[customer_id]
    admin_id = conversation['admin_id']
    order_id = conversation['order_id']
    
    try:
        # Создаем клавиатуру с кнопкой завершения для админа
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton('🛑 Завершить разговор', callback_data=f'end_conversation_admin:{order_id}:{customer_id}'))
        
        # Отправляем фото админу
        caption = (
            f'📸 <b>Фото от покупателя</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n'
            f'<b>Покупатель:</b> ID {customer_id}'
        )
        if message.caption:
            caption += f'\n\n<b>Комментарий:</b>\n{escape_html(message.caption)}'
        
        bot.send_photo(admin_id, message.photo[-1].file_id, caption=caption, reply_markup=keyboard)
        
        # Подтверждение покупателю
        bot.send_message(customer_id, '✅ Ваше фото доставлено администратору')
        
    except Exception as e:
        log_debug(f'Error in customer_photo_to_admin: {str(e)[:100]}')
        bot.send_message(customer_id, '❌ Ошибка при отправке фото. Попробуйте ещё раз.')


@bot.message_handler(content_types=['document'], func=lambda m: m.chat.id in pending_customer_conversation)
def customer_document_to_admin(message):
    """Документ/файл от покупателя к администратору"""
    customer_id = message.chat.id
    
    if customer_id not in pending_customer_conversation:
        return
    
    conversation = pending_customer_conversation[customer_id]
    admin_id = conversation['admin_id']
    order_id = conversation['order_id']
    
    try:
        # Создаем клавиатуру с кнопкой завершения для админа
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton('🛑 Завершить разговор', callback_data=f'end_conversation_admin:{order_id}:{customer_id}'))
        
        # Отправляем файл админу
        caption = (
            f'📎 <b>Файл от покупателя</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n'
            f'<b>Покупатель:</b> ID {customer_id}\n'
            f'<b>Файл:</b> {escape_html(message.document.file_name)}'
        )
        if message.caption:
            caption += f'\n\n<b>Комментарий:</b>\n{escape_html(message.caption)}'
        
        bot.send_document(admin_id, message.document.file_id, caption=caption, reply_markup=keyboard)
        
        # Подтверждение покупателю
        bot.send_message(customer_id, '✅ Ваш файл доставлен администратору')
        
    except Exception as e:
        log_debug(f'Error in customer_document_to_admin: {str(e)[:100]}')
        bot.send_message(customer_id, '❌ Ошибка при отправке файла. Попробуйте ещё раз.')


@bot.message_handler(content_types=['photo'], func=lambda m: m.from_user.id in pending_admin_replies and not (m.from_user.id in pending_admin_replies and pending_admin_replies.get(m.from_user.id, {}).get('step') == 'await_order_id_to_complete'))
def admin_photo_to_customer(message):
    """Фото от админа к покупателю"""
    admin_id = message.from_user.id
    
    if admin_id not in pending_admin_replies:
        return
    
    reply_info = pending_admin_replies[admin_id]
    if reply_info.get('step') == 'await_order_id_to_complete':
        return
    
    try:
        customer_id = reply_info['customer_id']
        order_id = reply_info['order_id']
        
        # Создаем клавиатуру с кнопкой завершения
        keyboard = InlineKeyboardMarkup()
        keyboard.add(InlineKeyboardButton('🛑 Завершить разговор', callback_data=f'end_conversation_customer:{order_id}:{customer_id}'))
        
        # Отправляем фото клиенту
        caption = (
            f'📸 <b>Фото от администратора</b>\n\n'
            f'<b>Заказ:</b> #{order_id}'
        )
        if message.caption:
            caption += f'\n\n<b>Комментарий:</b>\n{escape_html(message.caption)}'
        
        bot.send_photo(customer_id, message.photo[-1].file_id, caption=caption, reply_markup=keyboard)
        
        # Добавляем покупателя в режим активного диалога
        pending_customer_conversation[customer_id] = {
            'order_id': order_id,
            'admin_id': admin_id
        }
        
        # Подтверждение админу
        bot.send_message(admin_id, f'✅ Фото отправлено клиенту #{customer_id}')
        
    except Exception as e:
        log_debug(f'Error in admin_photo_to_customer: {str(e)[:100]}')
        bot.send_message(admin_id, '❌ Ошибка при отправке фото. Попробуйте ещё раз.')


def find_order_by_id(order_id):
    return next((order for order in get_order_list_raw() if order.get('order_id') == order_id), None)


def save_order(order):
    orders = get_order_list_raw()
    for idx, existing in enumerate(orders):
        if existing.get('order_id') == order.get('order_id'):
            orders[idx] = order
            save_json_file(ORDERS_FILE, orders)
            return order
    orders.append(order)
    save_json_file(ORDERS_FILE, orders)
    return order


def send_custom_order_price_request(order):
    user_id = order['user_id']
    
    # Клавиатура с опциями ответа
    reply_keyboard = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    reply_keyboard.row(KeyboardButton('📸 Отправить чек'), KeyboardButton('💬 Комментарий'))
    reply_keyboard.row(KeyboardButton('❌ Отклонить заказ'))
    
    bot.send_message(
        user_id,
        (
            f'✅ <b>Ваш заказ #{order["order_id"]} рассчитан!</b>\n\n'
            f'💰 <b>Цена:</b> <b>{order["price"]} ₽</b>\n\n'
            f'<b>📋 Реквизиты для оплаты:</b>\n{escape_html(order.get("payment_info", "Не указаны"))}\n\n'
            '<b>Что дальше?</b>\n'
            '• <b>Чек:</b> отправьте скриншот оплаты фото\n'
            '• <b>Комментарий:</b> напишите сообщение администратору\n'
            '• <b>Отклонить:</b> если цена вас не устраивает'
        ),
        reply_markup=reply_keyboard,
    )
    # Добавляем покупателя в режим ожидания ответа
    pending_customer_replies[user_id] = {
        'order_id': order['order_id'],
        'step': 'await_reply'
    }


@bot.message_handler(func=lambda message: is_admin(message.from_user.id) and message.text and message.text.startswith('/price'))
def admin_set_price(message):
    parts = message.text.split(maxsplit=3)
    if len(parts) < 4:
        bot.send_message(message.chat.id, 'Использование: /price <номер_заказа> <цена> <реквизиты>')
        return
    _, order_id_text, price_text, payment_info = parts
    if not order_id_text.isdigit():
        bot.send_message(message.chat.id, 'Номер заказа должен быть числом.')
        return
    order_id = int(order_id_text)
    order = find_order_by_id(order_id)
    if not order:
        bot.send_message(message.chat.id, f'Заказ #{order_id} не найден.')
        return
    try:
        price_value = float(price_text.replace(',', '.'))
        if price_value.is_integer():
            price_value = int(price_value)
    except ValueError:
        bot.send_message(message.chat.id, 'Цена должна быть числом, например: 2500')
        return
    order['price'] = price_value
    order['payment_info'] = payment_info.strip()
    order['status'] = 'Ожидает оплаты'
    save_order(order)
    send_custom_order_price_request(order)
    bot.send_message(message.chat.id, f'Цена заказа #{order_id} установлена и отправлена клиенту.')


# ========== ОБРАБОТЧИКИ ОТВЕТОВ ПОКУПАТЕЛЯ НА ЦЕНУ ==========

@bot.message_handler(func=lambda m: m.chat.id in pending_customer_replies and m.text == '❌ Отклонить заказ')
def customer_reject_order(message):
    """Покупатель отклоняет заказ"""
    chat_id = message.chat.id
    if chat_id not in pending_customer_replies:
        return
    
    reply_info = pending_customer_replies[chat_id]
    order_id = reply_info['order_id']
    order = find_order_by_id(order_id)
    
    if not order:
        bot.send_message(chat_id, 'Заказ не найден.')
        pending_customer_replies.pop(chat_id, None)
        return
    
    # Обновляем статус
    order['status'] = 'Отклонен клиентом ❌'
    save_order(order)
    pending_customer_replies.pop(chat_id, None)
    
    # Уведомляем админов
    text = (
        f'⚠️ <b>Заказ #{order_id} отклонен клиентом</b>\n\n'
        f'<b>Причина:</b> Цена не устраивает\n'
        f'<b>Статус:</b> {escape_html(order["status"])}'
    )
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, text)
        except:
            pass
    
    # Уведомляем покупателя
    bot.send_message(
        chat_id,
        '❌ <b>Заказ отклонен</b>\n\n'
        'Администратор был уведомлен. Если у вас есть вопросы, используйте кнопку 📞 Поддержка.',
        reply_markup=main_menu,
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_customer_replies and m.text == '💬 Комментарий')
def customer_wants_to_comment(message):
    """Покупатель хочет отправить комментарий вместо чека"""
    chat_id = message.chat.id
    reply_info = pending_customer_replies.get(chat_id)
    if not reply_info:
        return
    
    reply_info['step'] = 'await_comment'
    bot.send_message(
        chat_id,
        '💬 <b>Напишите ваше сообщение администратору</b>\n\n'
        'Например:\n'
        '• Я оплачу завтра\n'
        '• Можно ли снизить цену?\n'
        '• Есть вопросы по заказу\n\n'
        'Или нажмите Отмена для возврата к меню',
        reply_markup=None,
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_customer_replies and pending_customer_replies.get(m.chat.id, {}).get('step') == 'await_comment')
def customer_send_comment(message):
    """Покупатель отправляет комментарий админу"""
    chat_id = message.chat.id
    if not message.text:
        bot.send_message(chat_id, 'Пожалуйста, напишите текст сообщения.')
        return
    
    reply_info = pending_customer_replies.get(chat_id)
    if not reply_info:
        return
    
    order_id = reply_info['order_id']
    order = find_order_by_id(order_id)
    
    if not order:
        bot.send_message(chat_id, 'Заказ не найден.')
        pending_customer_replies.pop(chat_id, None)
        return
    
    # Сохраняем комментарий
    order['customer_comment'] = message.text
    order['status'] = 'Ожидает подтверждения (комментарий от клиента)'
    save_order(order)
    
    # Уведомляем админов
    text = (
        f'💬 <b>Комментарий от клиента к заказу #{order_id}</b>\n\n'
        f'<b>Заказ:</b> #{order_id}\n'
        f'<b>Цена:</b> {order.get("price", "—")} ₽\n'
        f'<b>Контакт:</b> {escape_html(order.get("contact", "—"))}\n\n'
        f'<b>Сообщение:</b>\n{escape_html(message.text)}\n\n'
        f'<b>Покупатель:</b> {escape_html(order.get("user_display", "—"))}'
    )
    
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton(
        '💬 Ответить покупателю',
        callback_data=f'admin_reply:{order_id}:{order["user_id"]}'
    ))
    
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, text, reply_markup=keyboard)
        except:
            pass
    
    pending_customer_replies.pop(chat_id, None)
    
    bot.send_message(
        chat_id,
        '✅ <b>Ваше сообщение отправлено администратору</b>\n\n'
        'Администратор свяжется с вами в ближайшее время.',
        reply_markup=main_menu,
    )


@bot.message_handler(content_types=['photo', 'document'], func=lambda m: m.chat.id in pending_customer_replies and pending_customer_replies.get(m.chat.id, {}).get('step') == 'await_reply')
def customer_send_payment_proof(message):
    """Покупатель отправляет чек/скриншот оплаты"""
    chat_id = message.chat.id
    reply_info = pending_customer_replies.get(chat_id)
    
    if not reply_info:
        return
    
    order_id = reply_info['order_id']
    order = find_order_by_id(order_id)
    
    if not order:
        bot.send_message(chat_id, 'Заказ не найден.')
        pending_customer_replies.pop(chat_id, None)
        return
    
    # Извлекаем photo
    payment_photo_id = None
    if getattr(message, 'photo', None):
        payment_photo_id = message.photo[-1].file_id
    elif getattr(message, 'document', None):
        mime_type = getattr(message.document, 'mime_type', '')
        if mime_type.startswith('image/'):
            payment_photo_id = message.document.file_id
    
    if not payment_photo_id:
        bot.send_message(chat_id, '❌ Пожалуйста, отправьте <b>фото</b> чека.')
        return
    
    # Сохраняем чек
    order['payment_photo_id'] = payment_photo_id
    order['status'] = 'Ожидает подтверждения оплаты'
    save_order(order)
    
    # Уведомляем админов с фото
    text = (
        f'📸 <b>Клиент отправил чек к заказу #{order_id}</b>\n\n'
        f'<b>Заказ:</b> #{order_id}\n'
        f'<b>Цена:</b> {order.get("price", "—")} ₽\n'
        f'<b>Статус:</b> {escape_html(order.get("status", "—"))}\n'
        f'<b>Контакт:</b> {escape_html(order.get("contact", "—"))}\n'
        f'<b>Покупатель:</b> {escape_html(order.get("user_display", "—"))}'
    )
    
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton(
        '✅ Подтвердить', 
        callback_data=f'confirm_payment:{order_id}:{chat_id}'
    ))
    keyboard.add(InlineKeyboardButton(
        '❌ Отклонить', 
        callback_data=f'reject_payment:{order_id}:{chat_id}'
    ))
    keyboard.add(InlineKeyboardButton(
        '💬 Ответить',
        callback_data=f'admin_reply:{order_id}:{order["user_id"]}'
    ))
    
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, text, reply_markup=keyboard)
            bot.send_photo(admin_id, payment_photo_id, caption='Скриншот оплаты')
        except:
            pass
    
    pending_customer_replies.pop(chat_id, None)
    
    bot.send_message(
        chat_id,
        '✅ <b>Чек получен!</b>\n\n'
        'Администратор проверит оплату и свяжется с вами.',
        reply_markup=main_menu,
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_customer_replies and m.text == '📸 Отправить чек')
def customer_wants_to_send_check(message):
    """Покупатель нажимает кнопку отправить чек"""
    chat_id = message.chat.id
    reply_info = pending_customer_replies.get(chat_id)
    if not reply_info:
        return
    
    reply_info['step'] = 'await_reply'
    bot.send_message(
        chat_id,
        '📸 <b>Отправьте скриншот оплаты</b>\n\n'
        'Пожалуйста, отправьте фото чека или скриншота подтверждения платежа.',
        reply_markup=None,
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_customer_replies)
def customer_reply_other_text(message):
    """Прочие текстовые сообщения от покупателя в режиме ответа"""
    chat_id = message.chat.id
    if chat_id not in pending_customer_replies or not message.text:
        return
    
    # Показываем варианты ответа заново
    reply_keyboard = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    reply_keyboard.row(KeyboardButton('📸 Отправить чек'), KeyboardButton('💬 Комментарий'))
    reply_keyboard.row(KeyboardButton('❌ Отклонить заказ'))
    
    bot.send_message(
        chat_id,
        '❓ <b>Пожалуйста, выберите опцию:</b>',
        reply_markup=reply_keyboard,
    )




@bot.message_handler(func=lambda message: message.text is not None and message.text.lower().startswith('ассистент'))
def assistant_answer(message):
    if is_user_in_pending_flow(message.chat.id):
        return
    if not (OPENAI_API_KEY or GOOGLE_API_KEY):
        bot.send_message(
            message.chat.id,
            'ИИ-ассистент не настроен. Добавьте OPENAI_API_KEY или GOOGLE_API_KEY в файл .env и перезапустите бота.',
        )
        return
    query = message.text.split(' ', 1)
    if len(query) == 1 or not query[1].strip():
        bot.send_message(message.chat.id, 'Напишите, пожалуйста, вопрос после слова «ассистент».')
        return
    bot.send_chat_action(message.chat.id, 'typing')
    answer = ask_ai_assistant(query[1].strip())
    bot.send_message(message.chat.id, answer)


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('addcart:'))
def addcart_handler(call):
    _, code = call.data.split(':', maxsplit=1)
    item = find_item_by_code(code)
    if not item:
        bot.answer_callback_query(call.id, 'Товар не найден.')
        return
    add_item_to_cart(call.from_user.id, item)
    bot.answer_callback_query(call.id, f"Добавлено {item['name']} в корзину.")
    bot.send_message(call.from_user.id, f"✅ {item['name']} добавлен(а) в корзину.")
    send_cart_message(call.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data == 'show_cart')
def show_cart_callback(call):
    bot.answer_callback_query(call.id)
    show_purchase_history(call.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data == 'main_menu')
def main_menu_callback(call):
    bot.answer_callback_query(call.id)
    bot.send_message(call.from_user.id, 'Главное меню:', reply_markup=main_menu)


@bot.callback_query_handler(func=lambda call: call.data == 'clearcart')
def clearcart_handler(call):
    cart = get_user_cart(call.from_user.id)
    if not cart:
        bot.answer_callback_query(call.id, 'Корзина уже пуста.')
        return
    clear_user_cart(call.from_user.id)
    bot.answer_callback_query(call.id, 'Корзина очищена.')
    bot.send_message(call.from_user.id, 'Ваша корзина очищена.')


@bot.callback_query_handler(func=lambda call: call.data == 'checkout')
def checkout_handler(call):
    cart = get_user_cart(call.from_user.id)
    if not cart:
        bot.answer_callback_query(call.id, 'Корзина пуста.')
        return
    pending_checkout[call.from_user.id] = True
    bot.answer_callback_query(call.id)
    bot.send_message(call.from_user.id, 'Напишите, пожалуйста, контакт или адрес для оформления заказа.')


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('admin:'))
def admin_callback_handler(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, 'Нет доступа к админ-панели.')
        return
    if call.data == 'admin:show_orders':
        orders = get_order_list_raw()
        text = format_orders_for_admin(orders)
        for chunk in [text[i:i+4000] for i in range(0, len(text), 4000)]:
            bot.send_message(call.from_user.id, chunk)
        bot.answer_callback_query(call.id)
    elif call.data == 'admin:complete_order':
        bot.answer_callback_query(call.id)
        bot.send_message(
            call.from_user.id,
            '<b>✅ Завершить заказ</b>\n\n'
            'Введите номер заказа (например: 123)'
        )
        pending_admin_replies[call.from_user.id] = {'step': 'await_order_id_to_complete'}
    elif call.data == 'admin:clear_orders':
        clear_orders()
        bot.answer_callback_query(call.id, 'Все заказы очищены.')
        bot.send_message(call.from_user.id, 'Заказы успешно удалены.')


# ========== ОБРАБОТЧИКИ ЗАВЕРШЕНИЯ РАЗГОВОРА ==========

@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('end_conversation_customer:'))
def end_conversation_customer_handler(call):
    """Покупатель завершает разговор с админом"""
    try:
        parts = call.data.split(':')
        if len(parts) != 3:
            bot.answer_callback_query(call.id, 'Ошибка данных.')
            return
        
        order_id = parts[1]
        customer_id = int(parts[2])
        
        if call.from_user.id != customer_id:
            bot.answer_callback_query(call.id, 'У вас нет прав завершать этот разговор.')
            return
        
        # Получаем информацию о разговоре
        conversation = pending_customer_conversation.get(customer_id)
        if not conversation:
            bot.answer_callback_query(call.id, 'Разговор уже завершен.')
            return
        
        admin_id = conversation.get('admin_id')
        
        # Уведомляем админа
        if admin_id:
            try:
                bot.send_message(
                    admin_id,
                    f'⚠️ <b>Покупатель завершил разговор</b>\n\n'
                    f'<b>Заказ:</b> #{order_id}\n'
                    f'<b>Покупатель:</b> ID {customer_id}'
                )
            except:
                pass
        
        # Удаляем из режима разговора
        pending_customer_conversation.pop(customer_id, None)
        
        # Отвечаем покупателю
        bot.answer_callback_query(call.id, '✅ Разговор завершен')
        bot.send_message(
            customer_id,
            '✅ <b>Разговор завершен</b>\n\n'
            'Если у вас остались вопросы, используйте кнопку 📞 Поддержка.',
            reply_markup=main_menu
        )
        
    except Exception as e:
        log_debug(f'Error in end_conversation_customer_handler: {str(e)[:100]}')
        bot.answer_callback_query(call.id, '❌ Ошибка при завершении разговора.')


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('end_conversation_admin:'))
def end_conversation_admin_handler(call):
    """Администратор завершает разговор с покупателем"""
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, '❌ Нет доступа.')
        return
    
    try:
        parts = call.data.split(':')
        if len(parts) != 3:
            bot.answer_callback_query(call.id, 'Ошибка данных.')
            return
        
        order_id = parts[1]
        customer_id = int(parts[2])
        
        # Проверяем что админ отвечал этому клиенту
        conversation = pending_customer_conversation.get(customer_id)
        if not conversation or conversation.get('admin_id') != call.from_user.id:
            bot.answer_callback_query(call.id, 'Вы не ведете разговор с этим клиентом.')
            return
        
        # Уведомляем клиента
        try:
            bot.send_message(
                customer_id,
                f'✅ <b>Администратор завершил разговор</b>\n\n'
                f'<b>Заказ:</b> #{order_id}\n\n'
                f'Администратор завершил разговор. Если у вас остались вопросы, используйте кнопку 📞 Поддержка.',
                reply_markup=main_menu
            )
        except:
            pass
        
        # Удаляем из режима разговора
        pending_customer_conversation.pop(customer_id, None)
        
        # Удаляем админа из режима ответа если он там был
        admin_replies = pending_admin_replies.get(call.from_user.id)
        if admin_replies and admin_replies.get('customer_id') == customer_id:
            pending_admin_replies.pop(call.from_user.id, None)
        
        # Отвечаем админу
        bot.answer_callback_query(call.id, f'✅ Разговор с покупателем #{customer_id} завершен')
        bot.send_message(
            call.from_user.id,
            f'✅ <b>Разговор завершен</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n'
            f'<b>Покупатель:</b> ID {customer_id}'
        )
        
    except Exception as e:
        log_debug(f'Error in end_conversation_admin_handler: {str(e)[:100]}')
        bot.answer_callback_query(call.id, '❌ Ошибка при завершении разговора.')


# ========== ОБРАБОТЧИКИ ПОДТВЕРЖДЕНИЯ ПЛАТЕЖА АДМИНОМ ==========

@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('confirm_payment:'))
def confirm_payment_handler(call):
    """Админ подтверждает платёж"""
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, '❌ Нет доступа.')
        return
    
    try:
        parts = call.data.split(':')
        if len(parts) != 3:
            bot.answer_callback_query(call.id, 'Ошибка данных.')
            return
        
        order_id = int(parts[1])
        customer_id = int(parts[2])
        
        order = find_order_by_id(order_id)
        if not order:
            bot.answer_callback_query(call.id, f'❌ Заказ #{order_id} не найден.')
            return
        
        # Обновляем статус
        order['status'] = 'Оплачен ✅'
        save_order(order)
        
        # Уведомляем админа
        bot.answer_callback_query(call.id, f'✅ Платёж заказа #{order_id} подтверждён!')
        bot.send_message(
            call.from_user.id,
            f'✅ <b>Платёж подтверждён</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n'
            f'<b>Сумма:</b> {order.get("price", "—")} ₽\n'
            f'<b>Статус:</b> Оплачен ✅\n\n'
            f'Клиент будет уведомлён.'
        )
        
        # Уведомляем клиента
        try:
            bot.send_message(
                customer_id,
                f'✅ <b>Ваш платёж подтвержден!</b>\n\n'
                f'<b>Заказ:</b> #{order_id}\n'
                f'<b>Сумма:</b> {order.get("price", "—")} ₽\n\n'
                f'Спасибо за покупку! 🎉\n'
                f'Администратор начнёт обработку вашего заказа.',
                reply_markup=main_menu,
            )
        except:
            pass
        
    except Exception as e:
        log_debug(f'Error in confirm_payment_handler: {str(e)[:100]}')
        bot.answer_callback_query(call.id, '❌ Ошибка при подтверждении платежа.')


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('reject_payment:'))
def reject_payment_handler(call):
    """Админ отклоняет платёж"""
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, '❌ Нет доступа.')
        return
    
    try:
        parts = call.data.split(':')
        if len(parts) != 3:
            bot.answer_callback_query(call.id, 'Ошибка данных.')
            return
        
        order_id = int(parts[1])
        customer_id = int(parts[2])
        
        order = find_order_by_id(order_id)
        if not order:
            bot.answer_callback_query(call.id, f'❌ Заказ #{order_id} не найден.')
            return
        
        # Обновляем статус
        order['status'] = 'Платёж отклонён ❌'
        save_order(order)
        
        # Уведомляем админа
        bot.answer_callback_query(call.id, f'⚠️ Платёж заказа #{order_id} отклонён.')
        bot.send_message(
            call.from_user.id,
            f'⚠️ <b>Платёж отклонён</b>\n\n'
            f'<b>Заказ:</b> #{order_id}\n'
            f'<b>Статус:</b> Платёж отклонён ❌\n\n'
            'Клиент будет уведомлён и сможет связаться с вами.'
        )
        
        # Уведомляем клиента
        try:
            bot.send_message(
                customer_id,
                f'⚠️ <b>Платёж по заказу #{order_id} отклонён</b>\n\n'
                f'<b>Причина:</b> Платёж не прошёл верификацию\n\n'
                'Пожалуйста, свяжитесь с администратором через кнопку 📞 Поддержка.',
                reply_markup=main_menu,
            )
        except:
            pass
        
    except Exception as e:
        log_debug(f'Error in reject_payment_handler: {str(e)[:100]}')
        bot.answer_callback_query(call.id, '❌ Ошибка при отклонении платежа.')


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('admin_reply:'))
def admin_reply_handler(call):
    """Обработчик нажатия на кнопку 'Ответить заказчику'"""
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, 'Нет доступа.')
        return
    
    try:
        parts = call.data.split(':')
        if len(parts) != 3:
            bot.answer_callback_query(call.id, 'Некорректные данные.')
            return
        
        order_id = parts[1]
        customer_id = int(parts[2])
        
        # Сохраняем состояние админа
        pending_admin_replies[call.from_user.id] = {
            'order_id': order_id,
            'customer_id': customer_id,
        }
        
        bot.answer_callback_query(call.id, '✅ Режим ответа активирован')
        bot.send_message(
            call.from_user.id,
            f'💬 <b>Режим переписки активирован</b>\n\n'
            f'Заказ: <b>#{order_id}</b>\n'
            f'Клиент: <b>ID {customer_id}</b>\n\n'
            f'Напишите сообщение клиенту. Для выхода напишите /exit_reply'
        )
    except Exception as e:
        log_debug(f'Error in admin_reply_handler: {str(e)[:100]}')
        bot.answer_callback_query(call.id, '❌ Ошибка при активации режима ответа.')





def _catalog_flow_active(message):
    info = pending_product_selection.get(message.chat.id)
    return info and info.get('flow') in ('catalog', 'catalog_custom')


def _catalog_step(message, step):
    if not _catalog_flow_active(message):
        return False
    return pending_product_selection[message.chat.id].get('step') == step


def _is_image_message(message):
    if getattr(message, 'photo', None):
        return True
    document = getattr(message, 'document', None)
    return bool(document and getattr(document, 'mime_type', '').startswith('image/'))


def _get_image_file_id(message):
    if getattr(message, 'photo', None):
        return message.photo[-1].file_id
    document = getattr(message, 'document', None)
    if document and getattr(document, 'mime_type', '').startswith('image/'):
        return document.file_id
    return None


@bot.message_handler(content_types=['photo', 'document'], func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') != 'await_payment')
def catalog_size_photo_handler(message):
    """Обработчик фото/документов на шаге await_size_photo"""
    chat_id = message.chat.id
    info = pending_product_selection.get(chat_id)
    if not info:
        bot.send_message(chat_id, 'Сеанс истёк. Напишите /start для начала.')
        return
    
    step = info.get('step')
    
    # Если ждем размер - принимаем фото
    if step == 'await_size_photo':
        # Проверяем есть ли фото
        has_photo = getattr(message, 'photo', None) is not None
        has_image_doc = False
        if getattr(message, 'document', None):
            mime_type = getattr(message.document, 'mime_type', '')
            has_image_doc = mime_type.startswith('image/')
        
        if not has_photo and not has_image_doc:
            bot.send_message(chat_id, '❌ Пожалуйста, отправьте <b>фото</b> товара.')
            return
        
        # Извлекаем file_id
        photo_file_id = None
        if has_photo:
            photo_file_id = message.photo[-1].file_id
        elif has_image_doc:
            photo_file_id = message.document.file_id
        
        if not photo_file_id:
            bot.send_message(chat_id, 'Ошибка: не удалось получить фото.')
            return
        
        # Переходим на следующий шаг
        info['size_photo_id'] = photo_file_id
        info['step'] = 'await_size'
        bot.send_message(
            chat_id,
            '✅ <b>Фото получено!</b>\n\n'
            'Теперь укажите размер товара текстом (например: M, 42, 27).',
        )
    
    # На других шагах - фото не нужно
    elif step == 'await_size':
        bot.send_message(chat_id, 'На этом шаге нужен размер <b>текстом</b>, не фото.')


@bot.message_handler(func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_size')
def catalog_size_text_handler(message):
    info = pending_product_selection[message.chat.id]
    if not message.text:
        bot.send_message(message.chat.id, 'Укажите размер товара текстом (например: M, 42, 27).')
        return
    size = sanitize_text(message.text, MAX_SIZE_LENGTH)
    if not size:
        bot.send_message(message.chat.id, 'Укажите размер товара текстом (например: M, 42, 27).')
        return
    info['size'] = size
    
    # Спрашиваем цвет
    info['step'] = 'await_color'
    bot.send_message(
        message.chat.id,
        f'Размер: <b>{escape_html(size)}</b>\n\nУкажите желаемый цвет или другие характеристики товара (например: черный, красный, бежевый).',
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_color')
def catalog_color_text_handler(message):
    info = pending_product_selection[message.chat.id]
    if not message.text:
        bot.send_message(message.chat.id, 'Укажите цвет или другие пожелания по внешнему виду товара. Например: черный, красный, бежевый.')
        return
    color = sanitize_text(message.text, MAX_SIZE_LENGTH)
    if not color:
        bot.send_message(message.chat.id, 'Укажите цвет или другие пожелания по внешнему виду товара. Например: черный, красный, бежевый.')
        return
    info['color'] = color
    info['step'] = 'await_height'
    bot.send_message(
        message.chat.id,
        f'Цвет: <b>{escape_html(color)}</b>\n\nУкажите рост в сантиметрах (например: 170).',
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_height')
def catalog_height_text_handler(message):
    info = pending_product_selection[message.chat.id]
    if not message.text:
        bot.send_message(message.chat.id, 'Укажите рост в сантиметрах, например: 170.')
        return
    height = sanitize_text(message.text, MAX_SIZE_LENGTH)
    if not height:
        bot.send_message(message.chat.id, 'Укажите рост в сантиметрах, например: 170.')
        return
    info['height'] = height
    info['step'] = 'await_weight'
    bot.send_message(
        message.chat.id,
        f'Рост: <b>{escape_html(height)}</b>\n\nУкажите вес в килограммах, например: 65.',
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_weight')
def catalog_weight_text_handler(message):
    info = pending_product_selection[message.chat.id]
    if not message.text:
        bot.send_message(message.chat.id, 'Укажите вес в килограммах, например: 65.')
        return
    weight = sanitize_text(message.text, MAX_SIZE_LENGTH)
    if not weight:
        bot.send_message(message.chat.id, 'Укажите вес в килограммах, например: 65.')
        return
    info['weight'] = weight
    info['step'] = 'await_comments'
    bot.send_message(
        message.chat.id,
        f'Вес: <b>{escape_html(weight)}</b>\n\nНапишите комментарии к заказу (материал, срок, пожелания по доставке и т.д.).',
    )


@bot.message_handler(func=lambda message: _catalog_step(message, 'await_size') and message.photo)
def catalog_size_wrong_type(message):
    bot.send_message(message.chat.id, 'На этом шаге нужен размер <b>текстом</b>, не фото.')


@bot.message_handler(func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_comments')
def catalog_comments_handler(message):
    info = pending_product_selection[message.chat.id]
    if not message.text:
        bot.send_message(message.chat.id, 'Напишите комментарии к заказу текстом.')
        return
    comments = sanitize_text(message.text, MAX_COMMENT_LENGTH)
    if not comments:
        bot.send_message(message.chat.id, 'Комментарий не может быть пустым.')
        return
    info['comments'] = comments
    info['step'] = 'await_contact'
    bot.send_message(
        message.chat.id,
        'Спасибо! Напишите, пожалуйста, контакт для связи: номер телефона, Telegram или адрес.',
    )


@bot.message_handler(func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_contact')
def catalog_contact_handler(message):
    chat_id = message.chat.id
    try:
        info = pending_product_selection.get(chat_id)
        if not info:
            bot.send_message(chat_id, 'Сеанс истёк. Напишите /start для начала.')
            return
        
        if not message.text:
            bot.send_message(chat_id, 'Пожалуйста, укажите контакт для связи с вами.')
            return
        
        contact = sanitize_text(message.text, MAX_COMMENT_LENGTH)
        if not contact:
            bot.send_message(chat_id, 'Пожалуйста, укажите контакт для связи с вами.')
            return
        
        info['contact'] = contact
        
        # КАТАЛОГ (📦 Заказать товар) - запрашиваем чек об оплате
        if info.get('flow') == 'catalog_selection':
            info['step'] = 'await_payment'
            remove_keyboard = ReplyKeyboardRemove()
            bot.send_message(
                chat_id,
                '💳 <b>Реквизиты для оплаты:</b>\n\n'
                f'<b>Карта:</b> {CARD_PAYMENT.get("card_number")}\n'
                f'<b>ФИО:</b> {CARD_PAYMENT.get("owner_name")}\n\n'
                '<b>📸 Отправьте скриншот платежа в чате</b>',
                reply_markup=remove_keyboard,
            )
            return
        
        # ИНДИВИДУАЛЬНЫЙ ЗАКАЗ (📝) - сохраняем и показываем спасибо
        order = save_custom_catalog_order(message, info)
        pending_product_selection.pop(chat_id, None)
        
        if order:
            notify_admins_catalog_order(order)
        
        bot.send_message(
            chat_id,
            '✅ <b>Спасибо!</b> Ваша заявка принята. Администратор скоро свяжется с вами.',
            reply_markup=main_menu,
        )
    except Exception as e:
        log_debug(f'Error in catalog_contact_handler: {str(e)[:100]}')
        try:
            bot.send_message(chat_id, '❌ Ошибка при оформлении заказа. Попробуйте ещё раз.')
        except:
            pass


@bot.message_handler(content_types=['photo', 'document'], func=lambda m: m.chat.id in pending_product_selection and pending_product_selection.get(m.chat.id, {}).get('step') == 'await_payment')
def catalog_payment_handler(message):
    """Обработчик чека платежа для каталога"""
    chat_id = message.chat.id
    try:
        info = pending_product_selection.get(chat_id)
        if not info:
            bot.send_message(chat_id, 'Сеанс истёк. Напишите /start для начала.')
            return
        
        # Проверяем есть ли фото
        has_photo = getattr(message, 'photo', None) is not None
        has_image_doc = False
        if getattr(message, 'document', None):
            mime_type = getattr(message.document, 'mime_type', '')
            has_image_doc = mime_type.startswith('image/')
        
        if not has_photo and not has_image_doc:
            bot.send_message(chat_id, '❌ Пожалуйста, отправьте <b>фото</b> или документ с чеком платежа.')
            return
        
        # Извлекаем file_id
        payment_photo_id = None
        if has_photo:
            payment_photo_id = message.photo[-1].file_id
        elif has_image_doc:
            payment_photo_id = message.document.file_id
        
        if not payment_photo_id:
            bot.send_message(chat_id, 'Ошибка: не удалось получить чек. Попробуйте ещё раз.')
            return
        
        # Сохраняем фото чека
        info['payment_photo_id'] = payment_photo_id
        
        # Сохраняем заказ
        order = save_custom_catalog_order(message, info)
        if not order:
            bot.send_message(chat_id, '❌ Ошибка при сохранении заказа. Попробуйте ещё раз.')
            return
        
        pending_product_selection.pop(chat_id, None)
        
        # Уведомляем администраторов
        notify_admins_catalog_order(order)
        
        # Отправляем подтверждение
        bot.send_message(
            chat_id,
            '✅ <b>Спасибо!</b> Ваш платёж получен. Администратор проверит чек и начнет обработку вашего заказа.',
            reply_markup=main_menu,
        )
    except Exception as e:
        log_debug(f'Error in catalog_payment_handler: {str(e)[:100]}')
        try:
            bot.send_message(chat_id, '❌ Ошибка при обработке платежа. Попробуйте ещё раз.')
        except:
            pass



def find_product_by_text(query: str):
    query = query.lower().strip()
    for category in products.values():
        for item in category:
            name = item['name'].lower()
            code = item['code'].lower()
            if query == name or query in name or name in query or query == code or query in code:
                return item
    return None


def send_product_card(chat_id, item):
    caption = (
        f"<b>{item['name']}</b>\n"
        f"Артикул: {item['code']}\n"
        f"Цена: {item['price']} ₽\n\n"
        'Выберите действие: добавьте в корзину, покажите корзину, оплатите сейчас, оформите товар или вернитесь в меню.'
    )
    keyboard = build_product_actions(item)
    photo_path = item.get('photo')
    if photo_path and os.path.exists(photo_path):
        with open(photo_path, 'rb') as photo_file:
            bot.send_photo(chat_id, photo_file, caption=caption, reply_markup=keyboard)
    elif photo_path:
        bot.send_message(chat_id, caption + '\n\nФото не найдено.', reply_markup=keyboard)
    else:
        bot.send_message(chat_id, caption, reply_markup=keyboard)


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('category:'))
def category_handler(call):
    """Обработчик выбора категории - запрашиваем фото товара"""
    parts = call.data.split(':', maxsplit=1)
    if len(parts) != 2:
        bot.answer_callback_query(call.id, 'Ошибка.')
        return
    
    category = parts[1]
    if category not in products:
        bot.answer_callback_query(call.id, 'Категория не найдена.')
        return
    
    chat_id = call.from_user.id
    flow = pending_product_selection.get(chat_id, {}).get('flow', 'custom_selection')
    
    # Сохраняем flow и категорию
    pending_product_selection[chat_id] = {
        'step': 'await_size_photo',
        'flow': flow,
        'category': category,
    }
    
    category_name = {
        'headwear': 'Головной убор',
        'tshirts': 'Футболку',
        'polo': 'Поло',
        'bottoms': 'Низ',
        'accessories': 'Аксессуары',
    }.get(category, category)
    
    msg_text = (
        f'📸 <b>Отправьте фото {category_name}</b>\n\n'
        f'Пожалуйста, отправьте фото товара, который вы хотите заказать.'
    )
    
    # Редактируем предыдущее сообщение вместо создания нового
    try:
        bot.edit_message_text(msg_text, chat_id, call.message.message_id)
        bot.answer_callback_query(call.id)
    except:
        # Если редактирование не удалось, отправляем новое сообщение
        bot.answer_callback_query(call.id)
        bot.send_message(chat_id, msg_text)






@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('paynow:'))
def paynow_handler(call):
    _, code = call.data.split(':', maxsplit=1)
    item = find_item_by_code(code)
    if not item:
        bot.answer_callback_query(call.id, 'Товар не найден.')
        return
    pending_payment_method[call.from_user.id] = {
        'item': item,
        'step': 'select_method',
    }
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.from_user.id,
        f'📦 Товар: {item["name"]}\n'
        f'💰 Стоимость: {item["price"]} ₽\n\n'
        f'Выберите способ оплаты:',
        reply_markup=build_payment_method_keyboard()
    )


@bot.callback_query_handler(func=lambda call: call.data and call.data.startswith('payment_method:'))
def payment_method_handler(call):
    _, method = call.data.split(':', maxsplit=1)
    if call.from_user.id not in pending_payment_method:
        bot.answer_callback_query(call.id, 'Сеанс истек. Выберите товар заново.')
        return
    
    payment_data = pending_payment_method[call.from_user.id]
    item = payment_data['item']
    payment_data['method'] = method
    
    bot.answer_callback_query(call.id)
    
    if method == 'card':
        payment_data['step'] = 'await_card_info'
        bot.send_message(
            call.from_user.id,
            f'💳 Оплата по карте\n\n'
            f'Пришлите данные для оплаты:\n'
            f'• Имя владельца карты\n'
            f'• Последние 4 цифры карты\n\n'
            f'Например: "Иван Петров 1234"',
        )
    elif method == 'transfer':
        payment_data['step'] = 'await_contact'
        bot.send_message(
            call.from_user.id,
            f'🏦 Банковский перевод\n\n'
            f'Реквизиты для переводов:\n\n'
            f'<b>Получатель:</b> Twins Shop\n'
            f'<b>Счет:</b> 40702810000000000000\n'
            f'<b>БИК:</b> 044525225\n\n'
            f'После перевода пришлите скриншот квитанции, пожалуйста.',
        )
    elif method == 'cash':
        payment_data['step'] = 'await_contact'
        bot.send_message(
            call.from_user.id,
            f'💵 Оплата при получении\n\n'
            f'Укажите ваш адрес доставки:\n\n'
            f'Товар будет отправлен, и вы оплатите при получении.',
        )


@bot.message_handler(func=lambda message: message.chat.id in pending_payment_method)
def pending_payment_handler(message):
    info = pending_payment_method[message.chat.id]
    method = info.get('method')
    item = info['item']
    
    if method == 'card' and info['step'] == 'await_card_info':
        if not message.text or not message.text.strip():
            bot.send_message(
                message.chat.id,
                'Пожалуйста, отправьте имя владельца карты и последние 4 цифры карты.'
            )
            return
        info['payment_info'] = message.text.strip()
        info['step'] = 'await_screenshot'
        bot.send_message(
            message.chat.id,
            '✅ Спасибо!\n\n'
            'Теперь пришлите скриншот оплаты в виде фото.\n'
            '(Админ проверит чек и подтвердит заказ)',
        )
        return

    if method == 'card' and info['step'] == 'await_screenshot':
        if not message.photo:
            bot.send_message(
                message.chat.id,
                'Пожалуйста, отправьте скриншот оплаты в виде фото.',
            )
            return
        photo_file_id = message.photo[-1].file_id
        order = add_payment_request(
            message.chat.id,
            item,
            payment_info=f"Карта: {info['payment_info']}",
            photo_file_id=photo_file_id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
        )
        notify_admins(order)
        pending_payment_method.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f'✅ Спасибо за заказ!\n\n'
            f'Товар: {item["name"]}\n'
            f'Сумма: {item["price"]} ₽\n'
            f'Способ оплаты: По карте\n\n'
            f'Администратор проверит чек и подтвердит ваш заказ в течение 2 часов. 📦\n\n'
            f'Выберите категорию одежды:',
            reply_markup=build_category_keyboard(),
        )
        return

    if method in ['transfer', 'cash'] and info['step'] == 'await_contact':
        if not message.text or not message.text.strip():
            bot.send_message(message.chat.id, 'Пожалуйста, укажите ваш адрес или контакт.')
            return
        
        info['contact'] = message.text.strip()
        
        if method == 'transfer':
            info['step'] = 'await_screenshot'
            bot.send_message(
                message.chat.id,
                'Спасибо! Теперь пришлите скриншот квитанции о переводе.',
            )
            return
        
        if method == 'cash':
            order = add_payment_request(
                message.chat.id,
                item,
                payment_info='Оплата при получении',
                username=message.from_user.username,
                full_name=message.from_user.full_name,
            )
            notify_admins(order)
            pending_payment_method.pop(message.chat.id, None)
            bot.send_message(
                message.chat.id,
                f'✅ Спасибо за заказ!\n\n'
                f'Товар: {item["name"]}\n'
                f'Сумма: {item["price"]} ₽\n'
                f'Способ оплаты: При получении\n'
                f'Адрес: {info["contact"]}\n\n'
                f'Наш курьер вскоре свяжется с вами для подтверждения доставки. 🚚\n\n'
                f'Выберите категорию одежды:',
                reply_markup=build_category_keyboard(),
            )
            return
    
    if method == 'transfer' and info['step'] == 'await_screenshot':
        if not message.photo:
            bot.send_message(
                message.chat.id,
                'Пожалуйста, отправьте скриншот квитанции в виде фото.',
            )
            return
        photo_file_id = message.photo[-1].file_id
        order = add_payment_request(
            message.chat.id,
            item,
            payment_info=f"Банковский перевод от {info.get('contact', 'клиент')}",
            photo_file_id=photo_file_id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
        )
        notify_admins(order)
        pending_payment_method.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f'✅ Спасибо за заказ!\n\n'
            f'Товар: {item["name"]}\n'
            f'Сумма: {item["price"]} ₽\n'
            f'Способ оплаты: Банковский перевод\n\n'
            f'Мы проверим платеж и отправим товар вам в течение 24 часов. 📦\n\n'
            f'Выберите категорию одежды:',
            reply_markup=build_category_keyboard(),
        )


@bot.callback_query_handler(func=lambda call: call.data == 'back:catalog')
def back_to_catalog(call):
    chat_id = call.from_user.id
    # Очищаем состояние заказа
    pending_product_selection.pop(chat_id, None)
    pending_payment_method.pop(chat_id, None)
    pending_checkout.pop(chat_id, None)
    pending_custom_payment.pop(chat_id, None)
    
    msg_text = 'Выберите категорию одежды:'
    
    # Редактируем предыдущее сообщение
    try:
        bot.edit_message_text(msg_text, chat_id, call.message.message_id, reply_markup=build_category_keyboard())
        bot.answer_callback_query(call.id)
    except:
        bot.answer_callback_query(call.id)
        bot.send_message(chat_id, msg_text, reply_markup=build_category_keyboard())


@bot.message_handler(func=lambda message: pending_checkout.get(message.chat.id, False))
def checkout_contact(message):
    if not message.text:
        bot.send_message(message.chat.id, 'Пожалуйста, отправьте контакт или адрес для оформления заказа.')
        return

    contact = message.text.strip()
    if not contact:
        bot.send_message(message.chat.id, 'Пожалуйста, отправьте контакт или адрес для оформления заказа.')
        return
    order = checkout_user(
        message.chat.id,
        contact,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
    )
    pending_checkout.pop(message.chat.id, None)
    bot.send_message(
        message.chat.id,
        f'Спасибо! Ваш заказ #{order["order_id"]} оформлен. Мы свяжемся с вами по указанным данным.',
        reply_markup=main_menu,
    )


@bot.message_handler(func=lambda message: message.text is not None and find_product_by_text(message.text) is not None)
def product_text_handler(message):
    if is_user_in_pending_flow(message.chat.id):
        return
    item = find_product_by_text(message.text)
    send_product_card(message.chat.id, item)


@bot.message_handler(
    func=lambda message: message.text is not None
    and (message.text.startswith('+') or message.text.isdigit())
    and not is_user_in_pending_flow(message.chat.id),
)
def order_info(message):
    bot.send_message(
        message.chat.id,
        'Спасибо! Мы получили ваши данные и свяжемся с вами для подтверждения заказа.',
        reply_markup=main_menu,
    )



if __name__ == '__main__':
    log_debug('Starting infinity_polling...')
    bot.infinity_polling()
