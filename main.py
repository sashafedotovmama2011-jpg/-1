import os
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# --- НАСТРОЙКИ ---
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("Переменная окружения BOT_TOKEN не задана! Добавь токен.")

TIME_LIMIT_HOURS = 24  # время на подтверждение

# Включаем логирование
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# --- ТЕКСТ ПРИВЕТСТВИЯ С ПРАВИЛАМИ ---
WELCOME_TEXT = """Здравствуйте, {name}!

Вы собираетесь вступить в группу родителей района Митино, воспитывающих детей с ОВЗ, инвалидностью, молодых и взрослых инвалидов «Особое Митино», входящую в АНО «МИР ОДИН НА ВСЕХ».

➡️ Вступая в группу, Вы подтверждаете, что воспитываете ребенка с ОВЗ или инвалидностью, молодого или взрослого инвалида.
➡️ Вступая в группу, Вы подтверждаете свое согласие с требованием группы о заполнении анкеты участника, https://forms.yandex.ru/u/6a3d367702848f966f66bea6, и обязуетесь заполнить ее в течение трех рабочих дней с даты вступления в группу. Вы согласны с тем, что в случае, если анкета не будет заполнена, админы вправе удалить Вас из группы.
➡️ Вступая в группу, Вы подтверждаете, что прочитали правила и согласны их выполнять:

Правила группы:

✅ Мы уважительно относимся ко всем участникам чата. В коммуникации придерживаемся принципов ненасильственного общения (нет манипуляциям, обесцениванию и другим видам психологического насилия).
✅ Не оцениваем друг друга публично, не оскорбляем. Если хочется дать корректирующую обратную связь, лучше сделать это лично (и бережно!).
✅ Общаясь друг с другом, мы помним, что у каждого из нас своя беда, она не может быть больше или меньше беды остальных участников чата, поэтому мы бережем нервы друг друга.
✅ В спорах не переходим на личности, оценивающие комментарии, аргументированно отстаиваем свое мнение.
✅ Мы переходим в личную переписку, как только обсуждение перестало быть релевантным широкому кругу родителей.
✅ Базово мы считаем, что то, что мы пишем в чат, не выходит за его пределы без согласия автора.

В группе запрещается:
❌ размещать ссылки на сторонние сообщества/чаты/сайты без согласования с админами.
❌ рассылать в личку участникам рекламу чего бы то ни было и кого бы то ни было.
❌ Использовать нецензурную лексику.
❌ Грубо оскорблять оппонента, обесценивать его достижения, его жизнь и его действия.
❌ Продажа товаров запрещена, кроме соответствующей подгруппы.

❗️ Если обсуждение всё-таки вышло за рамки правил и стало слишком горячим и активным, модератор может поставить чат на паузу (например, на час), чтобы все остыли и успели прочитать накопившиеся сообщения.
❗️ Если участник чата грубо нарушил правила, первый раз получает предупреждение, если второй раз — немой режим на сутки, с третьего раза — удаление из группы.

Надеемся, правила помогут сохранять здесь комфортную атмосферу. Пожалуйста, прежде чем написать, сверяйтесь с ними.

⏰ У вас есть {hours} часа на подтверждение. Нажмите кнопку ниже."""

# --- ХРАНИЛИЩЕ ---
# user_id -> {chat_id, deadline, confirmed, message_id}
pending_users: Dict[int, dict] = {}


def make_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("✅ Я прочитал(а) правила и согласен(на)", callback_data="confirm_rules"),
            InlineKeyboardButton("❌ Не согласен(на)", callback_data="reject_rules"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


async def handle_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Срабатывает, когда в группу входит новый участник."""
    message = update.message
    if not message or not message.new_chat_members:
        return

    chat = message.chat
    if chat.type not in ("group", "supergroup"):
        return

    for member in message.new_chat_members:
        if member.is_bot:
            continue

        user_id = member.id
        deadline = datetime.now() + timedelta(hours=TIME_LIMIT_HOURS)

        text = WELCOME_TEXT.format(name=member.full_name, hours=TIME_LIMIT_HOURS)

        sent_msg = await message.reply_text(text=text, reply_markup=make_keyboard())

        pending_users[user_id] = {
            "chat_id": chat.id,
            "deadline": deadline,
            "confirmed": False,
            "message_id": sent_msg.message_id,
        }
        logger.info(f"Новый участник {member.full_name} (id={user_id}) ожидает подтверждения до {deadline}")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает нажатия на кнопки подтверждения."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = query.data

    if user_id not in pending_users:
        await query.edit_message_text("ℹ️ Это сообщение уже неактуально.")
        return

    record = pending_users[user_id]
    chat_id = record["chat_id"]

    if data == "confirm_rules":
        record["confirmed"] = True
        pending_users.pop(user_id, None)
        await query.edit_message_text("✅ Спасибо! Вы подтвердили согласие с правилами. Добро пожаловать в группу!")
        logger.info(f"Пользователь {user_id} подтвердил правила.")

    elif data == "reject_rules":
        # Кикаем сразу при отказе
        pending_users.pop(user_id, None)
        try:
            # ban_chat_member с параметром only_if_banned=False по умолчанию
            # Используем unban после ban, чтобы пользователь мог вернуться позже
            await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
            await context.bot.unban_chat_member(chat_id=chat_id, user_id=user_id)
            await query.edit_message_text("❌ Вы отказались подтвердить правила. Вы исключены из группы.")
            logger.info(f"Пользователь {user_id} исключён за отказ от правил.")
        except Exception as e:
            logger.error(f"Не удалось исключить пользователя {user_id}: {e}")
            await query.edit_message_text("❌ Не удалось исключить. Обратитесь к админу.")


async def check_timeouts(context: ContextTypes.DEFAULT_TYPE):
    """Фоновая задача: раз в минуту проверяет просроченные подтверждения."""
    now = datetime.now()
    to_remove = []

    for user_id, record in pending_users.items():
        if record["confirmed"]:
            continue
        if now > record["deadline"]:
            to_remove.append(user_id)

    for user_id in to_remove:
        record = pending_users.pop(user_id)
        chat_id = record["chat_id"]
        try:
            await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
            await context.bot.unban_chat_member(chat_id=chat_id, user_id=user_id)
            logger.info(f"Пользователь {user_id} исключён: не подтвердил правила за {TIME_LIMIT_HOURS} ч.")
            # Пытаемся уведомить в чате
            await context.bot.send_message(
                chat_id=chat_id,
                text=f"⏰ Участник не подтвердил правила за {TIME_LIMIT_HOURS} часов и был удалён из группы.",
            )
        except Exception as e:
            logger.error(f"Не удалось исключить просрочившего пользователя {user_id}: {e}")


async def block_unconfirmed_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаляет сообщения от неподтвердивших участников."""
    message = update.message
    if not message:
        return

    user_id = message.from_user.id
    if user_id in pending_users and not pending_users[user_id]["confirmed"]:
        try:
            await message.delete()
            logger.info(f"Удалено сообщение от неподтвердившего пользователя {user_id}")
        except Exception as e:
            logger.error(f"Не удалось удалить сообщение от {user_id}: {e}")


def main():
    application = Application.builder().token(BOT_TOKEN).build()

    # Обработчик новых участников
    application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, handle_new_member))

    # Обработчик кнопок
    application.add_handler(CallbackQueryHandler(handle_callback))

    # Блокировка сообщений до подтверждения
    application.add_handler(MessageHandler(filters.ALL & ~filters.StatusUpdate.ALL, block_unconfirmed_messages))

    # Фоновая проверка таймаутов — каждые 60 секунд
    job_queue = application.job_queue
    job_queue.run_repeating(check_timeouts, interval=60, first=10)

    print("🤖 Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
