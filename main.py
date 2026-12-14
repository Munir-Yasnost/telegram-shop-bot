from dotenv import load_dotenv
import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

from html import escape

from data_base import init_db, add_cart_item, get_cart, decrease_cart_items, delete_cart_items, create_order, get_user_orders, get_order_details, update_order_status, get_all_orders, get_admin_order_details, get_orders_by_status
from aiogram.exceptions import TelegramForbiddenError

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")

ADMIN_ID = int(ADMIN_ID)

dp = Dispatcher()

class OrderForm(StatesGroup):
    name = State()
    phone = State()
    address = State()
    confirm = State()



PRODUCTS = {
    'laptop': {
        'name': "Ноутбук",
        'emoji': '💻',
        'price': 50000,
        'description': 'Ноутбук для работы и учебы'
    },
    'phone': {
        'name': 'Смартфон',
        'emoji': '📱',
        'price': 30000,
        'description': 'Современный смартфон'
    },
    'headphones': {
        'name': 'Наушники',
        'emoji': '🎧',
        'price': 5000,
        'description': 'Беспроводные наушники'
    }
}



ORDER_STATUSES = {
    'new':'🆕 Новый заказ',
    'confirmed':'✅ Подтверждён',
    'processing':'📦 Собирается',
    'shipping':'🚚 Передан в доставку',
    'delivered':'🏁 Доставлен',
    'cancelled':'❌ Отменён'
}



# КЛАВИАТУРА "НАЗАД"
def back_keyboard():

    back_keyboard = InlineKeyboardMarkup(
        inline_keyboard = [
            [
                InlineKeyboardButton(
                    text = '◀ Главное меню',
                    callback_data = 'back'
                )
            ]
        ]
    )
    return back_keyboard



# КЛАВИАТУРА МЕНЮ
def main_keyboard():
    buttons = [
        ('❓ Помощь', 'help'),
        ('💡 О боте', 'about'),
        ('✉️ Контакты', 'contacts'),
        ('🛍️ Каталог', 'catalog'),
        ('🛒 Корзина','cart'),
        ('📦 Мои заказы', 'orders')
    ]

    builder = InlineKeyboardBuilder()

    for text, data in buttons:
        builder.button(
            text = text,
            callback_data = data
        )

    builder.adjust(2, 2, 1)


    return builder.as_markup()



# КЛАВИАТУРА "К каталогу"
def back_catalog_keyboard():
    builder = InlineKeyboardBuilder()

    builder.button(
        text = '◀ К каталогу',
        callback_data = 'catalog'
    )
        
    builder.adjust(1)

    return builder.as_markup()



# КЛАВИАТУРА КАТАЛОГА
def catalog_keyboard():
    builder = InlineKeyboardBuilder()

    for product_id, product in PRODUCTS.items():
        builder.button(
            text = f'{product['emoji']}{product['name']}',
            callback_data = f'product:{product_id}'
        )

    builder.button(
        text = '◀ Главное меню',
        callback_data = 'back'
    )

    builder.adjust(1)

    return builder.as_markup()



# КЛАВИАТУРА ОПИСАНИЯ ТОВАРА
def product_keyboard(product_id):
    builder = InlineKeyboardBuilder()

    builder.button(
        text = "🛒 Добавить в корзину",
        callback_data = f'add:{product_id}'
    )

    builder.button(
        text = '◀ К каталогу',
        callback_data = 'catalog'
    )

    builder.adjust(1)

    return builder.as_markup()



def cart_keyboard(cart):
    builder = InlineKeyboardBuilder()

    for product_id, quantity in cart.items():
        product = PRODUCTS[product_id]

        builder.row(
            InlineKeyboardButton(
                text = f'{product['emoji']}{product['name']} — {quantity} шт.',
                callback_data = f'product:{product_id}'
            )
        )

        builder.row(
            InlineKeyboardButton(
                text = '➖',
                callback_data = f'cart:minus:{product_id}'
            ),

            InlineKeyboardButton(
                text = '➕',
                callback_data = f'cart:plus:{product_id}'
            ),

            InlineKeyboardButton(
                text = '❌',
                callback_data = f'cart:delete:{product_id}'
            )
        )

    builder.row(
        InlineKeyboardButton(
            text = '◀ К каталогу',
            callback_data = 'catalog'
        ),

                InlineKeyboardButton(
            text = '◀ Главное меню',
            callback_data = 'back'
        )
    )

    return builder.as_markup()



def cart_text(cart):
    total = 0
    text = '🛒 Моя корзина:\n'

    for product_id, quantity in cart.items():
        name = PRODUCTS[product_id]['name'] 
        emoji = PRODUCTS[product_id]['emoji']
        price = PRODUCTS[product_id]['price']
        total += PRODUCTS[product_id]['price'] * quantity
        
        text += f'\n{emoji} {name} — {quantity} шт. × {price:,} ₽\n'.replace(',','.')

    text += f'___________________________________\n'
    text += f'Итого: {total:,} ₽'.replace(',','.')

    return text



def order_confirm_keyboard():
    builder = InlineKeyboardBuilder()

    builder.button(
        text='✅ Подтвердить',
        callback_data='order:confirm'
    )

    builder.button(
        text='❌ Отменить',
        callback_data='order:cancel'
    )

    builder.adjust(2)
    return builder.as_markup()



def orders_keyboard(orders):
    builder = InlineKeyboardBuilder()

    for order_id, total, created_at in orders:
        builder.row(
            InlineKeyboardButton(
                text = f'📦 Заказ №{order_id} — {total:,} ₽'.replace(',', '.'),
                callback_data = f'order:view:{order_id}'
            )
        )

    builder.row(
        InlineKeyboardButton(
            text = '◀ Главное меню',
            callback_data = 'back'
        )
    )

    return builder.as_markup()



def back_to_orders_keyboard():
    builder = InlineKeyboardBuilder()

    builder.button(
        text = '◀️ К списку заказов',
        callback_data = 'orders'
    )

    return builder.as_markup()



def admin_keyboard():
    builder = InlineKeyboardBuilder()

    builder.button(
        text = '📋 Все заказы',
        callback_data = 'admin:orders:'
    )

    builder.button(
        text = '🆕 Новые заказы',
        callback_data = 'admin:orders:new'
    )

    builder.button(
        text = '◀️ Главное меню',
        callback_data = 'back'
    )
    builder.adjust(1, 1, 1)

    return builder.as_markup()



def admin_orders_keyboard(all_orders):
    builder = InlineKeyboardBuilder()

    for order_id, _, name, total_price, _, status in all_orders:
        builder.row(
            InlineKeyboardButton(
                text = f'№{order_id} | {name} | {total_price:,} ₽ | {ORDER_STATUSES.get(status, 'Статус уточняется')}'.replace(',', ' '),
                callback_data = f'admin:order:{order_id}'
            )
        )

    builder.row(
        InlineKeyboardButton(
            text = '◀️ Назад',
            callback_data = 'admin'
        )   
    )
    return builder.as_markup()



def admin_new_orders_keyboard(all_orders):
    builder = InlineKeyboardBuilder()

    for order_id, _, name, total_price, _, status in all_orders:
        builder.row(
            InlineKeyboardButton(
                text = f'№{order_id} | {name} | {total_price:,} ₽ | {ORDER_STATUSES.get(status, 'Статус уточняется')}'.replace(',', ' '),
                callback_data = f'admin:order:new:{order_id}'
            )
        )

    builder.row(
        InlineKeyboardButton(
            text = '◀️ Назад',
            callback_data = 'admin'
        )   
    )
    return builder.as_markup()



def admin_back_button():
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text = '◀️ В админ панель',
            callback_data = 'admin'
        )
    )
    return builder.as_markup()



def admin_back_to_orders(order_id):
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text = '✏️ Изменить статус',
            callback_data = f'admin:update_status:{order_id}'
        )
    )

    builder.row(
        InlineKeyboardButton(
            text = 'К списку заказов',
            callback_data = 'admin:orders:'
        )
    )
    return builder.as_markup()



def admin_back_to_new_orders(order_id):
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text = '✏️ Изменить статус',
            callback_data = f'admin:update_status:{order_id}'
        )
    )

    builder.row(
        InlineKeyboardButton(
            text = 'К списку заказов',
            callback_data = 'admin:orders:new'
        )
    )
    return builder.as_markup()



def admin_order_status_keyboard(order_id):
    builder = InlineKeyboardBuilder()

    for status in ORDER_STATUSES:
        builder.row(
            InlineKeyboardButton(
                text = ORDER_STATUSES.get(status, 'Статус'),
                callback_data = f'admin:status:{order_id}:{status}'
            )
        )

    builder.row(
        InlineKeyboardButton(
            text = 'Вернуться к заказу',
            callback_data = f'admin:order:{order_id}'
        )
    )
    return builder.as_markup()



async def render_admin_new_order_details(callback, order_id):

    details = await get_admin_order_details(order_id)

    if not details:
        await callback.answer(
            '❌ Заказ не найден',
            show_alert = True
        )
        return

    order_id = details[0][0]
    username = details[0][1]
    user_id = details[0][2]
    phone = details[0][3]
    address = details[0][4]
    created_at = details[0][5]
    status = details[0][6]
    total_price = details[0][7]

    text = f'Заказ №{order_id} \nКлиент: {username} \nID: {user_id} \nТелефон {phone} \nАдрес: {address} \nДата: {created_at} \nСтатус заказа: {ORDER_STATUSES.get(status, 'Статус уточняется')} \n\n'
    text += '───────────────────────\n'
    text += 'Товары:\n'

    for _, _, _, _, _, _, _, _, product_id, quantity, price in details:
        name = PRODUCTS[product_id]['name']
        emoji = PRODUCTS[product_id]['emoji']
        text += f'\n{emoji} {name} × {quantity} шт. — {price:,} ₽\n'.replace(',',' ')

    text += '───────────────────────\n'
    text += f'Итого: {total_price:,} ₽'.replace(',',' ')

    await callback.message.edit_text(
        text,
        reply_markup = admin_back_to_new_orders(order_id)
    )



async def render_admin_order_details(callback, order_id):

    details = await get_admin_order_details(order_id)

    if not details:
        await callback.answer(
            '❌ Заказ не найден',
            show_alert = True
        )
        return

    order_id = details[0][0]
    username = details[0][1]
    user_id = details[0][2]
    phone = details[0][3]
    address = details[0][4]
    created_at = details[0][5]
    status = details[0][6]
    total_price = details[0][7]

    text = f'Заказ №{order_id} \nКлиент: {username} \nID: {user_id} \nТелефон {phone} \nАдрес: {address} \nДата: {created_at} \nСтатус заказа: {ORDER_STATUSES.get(status, 'Статус уточняется')} \n\n'
    text += '───────────────────────\n'
    text += 'Товары:\n'

    for _, _, _, _, _, _, _, _, product_id, quantity, price in details:
        name = PRODUCTS[product_id]['name']
        emoji = PRODUCTS[product_id]['emoji']
        text += f'\n{emoji} {name} × {quantity} шт. — {price:,} ₽\n'.replace(',',' ')

    text += '───────────────────────\n'
    text += f'Итого: {total_price:,} ₽'.replace(',',' ')

    await callback.message.edit_text(
        text,
        reply_markup = admin_back_to_orders(order_id)
    )



async def notify_order_status(bot:Bot, order_id, status):

    order = await get_admin_order_details(order_id)

    if order:
        user_id = order[0][2]

        await bot.send_message(
            chat_id = user_id,
            text = f'🔔 Статус вашего заказа изменился! \nЗаказ №{order_id} \nНовый статус: {ORDER_STATUSES.get(status, 'Статус уточняется')}'
        )

    else:
        return

# ОБРАБАТЫВЕМ ВЫВЕДЕНИЕ МЕНЮ
@dp.message(CommandStart())
async def start(message: Message):

    await message.answer(
        'Выбери действие:',
        reply_markup=main_keyboard()
    )



# ОБРАБАТЫВАЕМ ВЫВЕДЕНИЕ ДОСТУПНЫХ КОМАНД
@dp.callback_query(F.data == 'help')
async def help_button(callback:CallbackQuery):

    await callback.message.edit_text(
        'Доступные команды:\n'
        '/start - главное меню\n'
        '/order - сделать заказ',
        reply_markup = back_keyboard()
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ ВЫВЕДЕНИЕ ОПИСАНИЯ БОТА
@dp.callback_query(F.data == 'about')
async def about_button(callback:CallbackQuery):

    await callback.message.edit_text(
        'Этот бот создан на Python с\nиспользованием aiogram',
        reply_markup = back_keyboard()
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ ВЫВЕДЕНИЕ КОНТАКТОВ
@dp.callback_query(F.data == 'contacts')
async def contacts_button(callback:CallbackQuery):

    await callback.message.edit_text(
        'Связатся с разработчиком',
        reply_markup = back_keyboard()
    )
    await callback.answer()



# ОБРАБАТЫВЕАМ ОТКРЫТИЕ КАТАЛОГА
@dp.callback_query(F.data == 'catalog')
async def catalog_button(callback:CallbackQuery):

    await callback.message.edit_text(
        'Каталог товаров\nВыбери товар:',
        reply_markup = catalog_keyboard()
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ ВЫВЕДЕНИЕ ОПИСАНИЯ ТОВАРА
@dp.callback_query(F.data.startswith('product:'))
async def catalog_buttons(callback:CallbackQuery):

    product_id = callback.data.split(':')[1]
    product_data = PRODUCTS.get(product_id, {})

    if not product_data:
        await callback.message.edit_text(
            'Извините товар не найден',
            reply_markup = back_catalog_keyboard()
        )
        await callback.answer()
        return


    await callback.message.edit_text(
        f'{product_data['emoji']}{product_data.get("name")}\n'
        f'Цена: {product_data.get("price")} ₽\n'
        f'Описание: {product_data.get("description")}',
        reply_markup = product_keyboard(product_id)
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ ДОБАВЛЕНИЕ В КОРЗИНУ
@dp.callback_query(F.data.startswith('add:'))
async def add_to_cart(callback:CallbackQuery):

    product_id = callback.data.split(':')[1]
    product_data = PRODUCTS.get(product_id, {})

    if not product_data:
        await callback.message.edit_text(
                'Извините товар не найден',
            reply_markup = back_catalog_keyboard()
        )
        await callback.answer()
        return

    user_id = callback.from_user.id

    await add_cart_item(user_id, product_id)

    await callback.answer(
        f'{product_data.get('name')} добавлен в корзину'
    )



# ОБРАБАТЫВАЕМ КОРЗИНУ
@dp.callback_query(F.data == 'cart')
async def show_cart(callback:CallbackQuery):

    user_id = callback.from_user.id
    cart = await get_cart(user_id)

    if not cart:
        await callback.answer(
            text = 'Ваша корзина пуста',
            show_alert = True
        )
        return

    await callback.message.edit_text(
        cart_text(cart),
        reply_markup = cart_keyboard(cart)
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ УВЕЛИЧЕНИЕ ТОВАРА В КОРЗИНЕ
@dp.callback_query(F.data.startswith('cart:plus:'))
async def increase_quantity(callback:CallbackQuery):

    user_id = callback.from_user.id
    product_id = callback.data.split(':')[2]

    await add_cart_item(user_id, product_id)
    cart = await get_cart(user_id)

    await callback.message.edit_text(
        cart_text(cart),
        reply_markup = cart_keyboard(cart)
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ УМЕНЬШЕНИЕ ТОВАРА В КОРЗИНЕ 
@dp.callback_query(F.data.startswith('cart:minus:'))
async def decrease_quantity(callback:CallbackQuery):

    user_id = callback.from_user.id
    product_id = callback.data.split(':')[2]

    succees = await decrease_cart_items(user_id, product_id)

    if not succees:
        await callback.answer(
            'Товар не найден',
            show_alert = True
        )
        return

    cart = await get_cart(user_id)

    if not cart:
        await callback.message.edit_text(
            'В корзине не осталось товаров',
            reply_markup = back_keyboard()
            )
        await callback.answer()
        return

    await callback.message.edit_text(
        cart_text(cart),
        reply_markup = cart_keyboard(cart)
    )
    await callback.answer()



# ОБРАБАТЫВЕМ УДАЛЕНИЕ ТОВАРА В КОРЗИНЕ
@dp.callback_query(F.data.startswith('cart:delete:'))
async def delete_product(callback:CallbackQuery):

    user_id = callback.from_user.id
    product_id = callback.data.split(':')[2]

    succes = await delete_cart_items(user_id, product_id)

    if not succes:
        await callback.answer(
            'Товар не найден',
            show_alert = True
        )
        return

    cart = await get_cart(user_id)

    if not cart:
        await callback.message.edit_text(
            'В корзине не осталось товаров',
            reply_markup = back_keyboard()
            )
        await callback.answer()
        return

    await callback.message.edit_text(
        cart_text(cart),
        reply_markup = cart_keyboard(cart)
    )
    await callback.answer()



# ОБРАБАТЫВАЕМ ОФОРМЛЕНИЕ ЗАКАЗА 
@dp.message(Command('order'))
async def start_order(message:Message, state:FSMContext):

    await state.set_state(OrderForm.name)
    await message.answer('Как вас зовут?')



# ПОЛУЧАЕМ ИМЯ ПОЛЬЗОВАТЕЛЯ 
@dp.message(OrderForm.name)
async def get_name(message:Message, state:FSMContext):

    name = message.text
    await state.update_data(name = name)

    await state.set_state(OrderForm.phone)
    await message.answer('Введите номер телефона')



# ПОЛУЧАЕМ НОМЕР ТЕЛЕФОНА ПОЛЬЗОВАТЕЛЯ 
@dp.message(OrderForm.phone)
async def get_phone(message:Message, state:FSMContext):

    phone = message.text
    await state.update_data(phone = phone)

    await state.set_state(OrderForm.address)
    await message.answer('Укажите адрес доставки')



# ПОЛУЧАЕМ АДРЕС ПОЛЬЗОВАТЕЛЯ
@dp.message(OrderForm.address)
async def get_address(message:Message, state:FSMContext):

    address = message.text
    await state.update_data(address = address)

    data = await state.get_data()

    await state.set_state(OrderForm.confirm)

    await message.answer(
        "🧾 <b>Подтверждение заказа</b>\n\n"
        "Пожалуйста, проверьте ваши данные:\n"
        "─────────────────────────────────────\n"
        f"👤 <b>Имя:</b> {escape(data['name'])}\n\n"
        f"📞 <b>Телефон:</b> {escape(data['phone'])}\n\n"
        f"🏠 <b>Адрес:</b> {escape(data['address'])}\n"
        "─────────────────────────────────────\n"
        "✅ Всё верно? Подтвердите оформление заказа.",
        parse_mode="HTML",
        reply_markup = order_confirm_keyboard()
        )



# ОФОРМЛЯЕМ ЗАКАЗ
@dp.callback_query(OrderForm.confirm, F.data == 'order:confirm')
async def confrirm_order(callback:CallbackQuery, state:FSMContext):

    user_id = callback.from_user.id
    data = await state.get_data()
    name = data['name']
    phone = data['phone']
    address = data['address']

    order_id = await create_order(user_id, name, phone, address, PRODUCTS)

    if order_id is None:
        await callback.message.edit_text(
            'Ваша корзина пуста, поэтому заказ не был оформлен. Добавьте товары и попробуйте снова', 
            reply_markup = back_keyboard()
        )
        await callback.answer()
        return 
    
    await callback.message.edit_text(
        f'✅ <b>Заказ №{order_id} успешно оформлен!</b>\n\n'
        'Спасибо за покупку!\n'
        'Мы свяжемся с вами для уточнения\n'
        'доставки.',
        parse_mode='HTML',
        reply_markup = back_keyboard()
    )

    await state.clear()
    await callback.answer()



# ОТМЕНЯЕМ ЗАКАЗ
@dp.callback_query(OrderForm.confirm, F.data == 'order:cancel')
async def cancel_order(callback:CallbackQuery, state:FSMContext):

    await callback.message.edit_text(
        '❌ Заказ отменён. Если что-то пошло не так — напишите нам',
        reply_markup = back_keyboard()
    )
    await state.clear()
    await callback.answer()



# СПИСОК ЗАКАЗОВ
@dp.callback_query(F.data == 'orders')
async def show_orders(callback:CallbackQuery):

    user_id = callback.from_user.id
    orders = await get_user_orders(user_id)

    if not orders:
        await callback.answer(
            '📦 У вас пока что нет заказов',
            show_alert=True
        )
        return

    await callback.message.edit_text(
        '📦 Мои заказы \n\n Выберите заказ для просмотра:',
        reply_markup = orders_keyboard(orders)
    )
    await callback.answer()



# ПОКАЗЫВАЕТ ДЕТАЛИ ЗАКАЗА
@dp.callback_query(F.data.startswith('order:view:'))
async def show_order_details(callback:CallbackQuery):

    user_id = callback.from_user.id
    order_id = callback.data.split(':')[2]

    details = await get_order_details(user_id, order_id)

    if not details:
        await callback.answer(
            '❌ Заказ не найден',
            show_alert = True
        )
        return

    order_id = details[0][0]
    created_at = details[0][1]
    total = details[0][2]
    status = details[0][3]

    text = f'📦 <b>Заказ №{order_id}</b> \n📅 Оформлен: {created_at} \nСтатус: {ORDER_STATUSES.get(status, 'Статус уточняется')} \n\n'.replace(',','.')
    text += f'<b>───────────────────────</b>\n'
    text += f'<b>🛒 Товары</b>\n'
    total_quantity = 0

    for _, _, _, _, product_id, quantity, price in details:
        name = PRODUCTS[product_id]['name']
        emoji = PRODUCTS[product_id]['emoji']
        total_quantity += quantity
        
        text += f'\n{emoji} <b>{name}</b> \n{quantity} шт. ⨯ {price:,} ₽\n'.replace(',',' ')

    text += f'<b>───────────────────────</b>\n'
    text += f'📦 Количество товаров: {total_quantity:,} шт.\n'.replace(',',' ')
    text += f'💳 <b>Итого: {total:,} ₽</b>'.replace(',',' ')

    await callback.message.edit_text(
        text,
        reply_markup = back_to_orders_keyboard(),
        parse_mode = 'HTML'
    )
    await callback.answer()



# ПРОВЕРКА ДОСТУПА К ПАНЕЛИ АДМИНА 
@dp.message(Command('admin'))
async def admin_check(message:Message):

    user_id = message.from_user.id

    if user_id == ADMIN_ID:
        await message.answer(
            '🔐 Добро пожаловать в \nадминистративную панель!',
            reply_markup = admin_keyboard()
            )

    else:
        await message.answer(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )



@dp.callback_query(F.data == "admin")
async def admin_check_data(callback:CallbackQuery):

    user_id = callback.from_user.id

    if user_id == ADMIN_ID:
        await callback.message.edit_text(
            '🔐 Добро пожаловать в \nадминистративную панель!',
            reply_markup = admin_keyboard()
            )

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )
    await callback.answer()



@dp.callback_query(F.data == ('admin:orders:'))
async def show_all_orders(callback:CallbackQuery):

    user_id = callback.from_user.id

    if user_id == ADMIN_ID:
        all_orders = await get_all_orders()

        if not all_orders:
            await callback.answer(
                'На данный момент оформленных заказов пока нет',
                show_alert = True
            )
            return

        await callback.message.edit_text(
            '📋 Все заказы',
            reply_markup = admin_orders_keyboard(all_orders)
        )
        await callback.answer()

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
        )
        await callback.answer()



@dp.callback_query(F.data.startswith('admin:order:new:'))
async def show_admin_new_order_details(callback:CallbackQuery):

    user_id = callback.from_user.id
    order_id = callback.data.split(':')[3]


    if user_id == ADMIN_ID:

        await render_admin_new_order_details(callback, order_id)
        await callback.answer()

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )
        await callback.answer()



@dp.callback_query(F.data.startswith('admin:order:'))
async def show_admin_order_details(callback:CallbackQuery):

    user_id = callback.from_user.id
    order_id = callback.data.split(':')[2]


    if user_id == ADMIN_ID:

        await render_admin_order_details(callback, order_id)
        await callback.answer()

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )
        await callback.answer()



@dp.callback_query(F.data.startswith("admin:update_status:"))
async def admin_order_statuses(callback:CallbackQuery):

    user_id = callback.from_user.id
    order_id = callback.data.split(':')[2]

    if user_id == ADMIN_ID:
        await callback.message.edit_text(
            'Выберите новый статус заказа:',
            reply_markup = admin_order_status_keyboard(order_id)
        )
        await callback.answer()

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )
        await callback.answer()



@dp.callback_query(F.data.startswith('admin:status:'))
async def admin_update_order_status(callback:CallbackQuery):

    order_id = callback.data.split(':')[2]
    status = callback.data.split(':')[3]
    user_id = callback.from_user.id

    if user_id == ADMIN_ID:
        success = await update_order_status(order_id, status)

        if success:
            await render_admin_order_details(callback, order_id)
            await callback.answer(
                '✅ Статус заказа успешно обновлён!',
                show_alert = True
            )
            try:

                await notify_order_status(callback.bot, order_id, status)

            except TelegramForbiddenError:
                print('Пользователь заблокировал бота')

        if not success:
            await callback.answer(
                '❌ Не удалось обновить статус заказа',
                show_alert = True
            )

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )
        await callback.answer()       



@dp.callback_query(F.data == 'admin:orders:new')
async def get_orders_with_new_status(callback:CallbackQuery):

    user_id = callback.from_user.id
    status = callback.data.split(':')[2]

    if user_id == ADMIN_ID:
        all_orders = await get_orders_by_status(status)

        if not all_orders:
            await callback.answer(
                'На данный момент новых заказов пока нет',
                show_alert = True
            )
            return

        await callback.message.edit_text(
            '📋 Все заказы со статусом "Новый"',
            reply_markup = admin_new_orders_keyboard(all_orders)
        )
        await callback.answer()
        

    else:
        await callback.message.edit_text(
            '⛔ Доступ запрещён.',
            reply_markup = back_keyboard()
            )
        await callback.answer()  



# ОБРАБАТЫВАЕМ "back"
@dp.callback_query(F.data == 'back')
async def back_button(callback:CallbackQuery):

    await callback.message.edit_text(
        'Выбери действие:',
        reply_markup = main_keyboard()
    )
    await callback.answer()



# ЗАПУСКАЕМ БОТА
async def main():
    if not TOKEN:
        raise RuntimeError("Не найден BOT_TOKEN в файле .env")

    await init_db()

    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())