#!/usr/bin/env python3.11
import os
import logging
import asyncio
import sys
from datetime import datetime

# ===== ПРОКСИ ДЛЯ PYTHONANYWHERE =====
os.environ["HTTP_PROXY"] = "http://proxy.server:3128"
os.environ["HTTPS_PROXY"] = "http://proxy.server:3128"
os.environ["http_proxy"] = "http://proxy.server:3128"
os.environ["https_proxy"] = "http://proxy.server:3128"
os.environ["REQUESTS_CA_BUNDLE"] = "/etc/ssl/certs/ca-certificates.crt"

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ChatMemberHandler, ContextTypes

# ========== КОНФИГУРАЦИЯ ==========
BOT_TOKEN = "8242619605:AAGq1hTdk5y5ihJz_Q55bMLI4pcIdQogpuE"
GROUP_ID = -1001234567890  # ЗАМЕНИТЕ НА РЕАЛЬНЫЙ ID ВАШЕЙ ГРУППЫ!

RULES_TEXT = """
Здравствуйте, Вы собираетесь вступить в группу "Услуги Митино и окрестности".
Ознакомьтесь пожалуйста с правилами группы

ПРАВИЛА ГРУППЫ

Вступая в данную группу, Вы соглашаетесь с ее правилами, обязуетесь их выполнять и предупреждены о штрафах за их нарушение

📝Данная Группа создана для поиска услуг в Митино и ближайших районах (для услуг репетиторов, нянь и домашнего персонала; вакансий есть соответствующие группы. Просьба публиковать там, или это будет расцениваться как реклама).

✴️ На данный момент реклама возможна только в группах Макс. Она должна быть замаркирована. 38-фз ст 18.1. Пишите в лс админам) 👩‍🔧

☝️В группе возможно размещение информационных сообщений. Без выделений текста, без фото/видео/коллажа/без призывов/цен. Такое сообщение можно публиковать ОДИН раз в неделю без маркировки.

🙋Просьба уважительно обращаться друг к другу.

❌За рекламу в личку участникам группы, удаляем; за повторное размещение рекламы без маркировки и согласования делаем предупреждение, потом удаляем из группы.

‼️Посты в группе только по теме услуг (за исключением согласованной с админами рекламы)

❌Не обсуждаем объявления друг друга. Все обсуждения в ЛС или в группе для общения (ссылка у админов)!

‼️Если не согласны с чем-то или увидели нарушение - пишите админам в лс.

‼️‼️За содержание текста сообщений ответственны авторы сообщений. Админы за это ответственность не несут.

‼️Ссылки на другие группы по согласованию с админами

🚫В группе запрещено выкладывать информацию о любых денежных сборах и информацию, противоречащую законодательству Российской Федерации

При несоблюдении правил группы удаление❌

Подтвердите пожалуйста что ознакомлены и согласны с правилами
"""

# ========== ЛОГИРОВАНИЕ ==========
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Хранилище ожидающих пользователей
pending_users = {}

# ========== КЛАВИАТУРА ==========
def get_rules_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("✅ Принимаю", callback_data="accept_rules"),
            InlineKeyboardButton("❌ Отказываюсь", callback_data="decline_rules"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

# ========== ОБРАБОТЧИК НОВЫХ УЧАСТНИКОВ ==========
async def handle_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Срабатывает при добавлении нового участника"""
    
    if update.chat_member.chat.id != GROUP_ID:
        return
    
    old_status = update.chat_member.old_chat_member.status
    new_status = update.chat_member.new_chat_member.status
    
    if old_status in ["member", "administrator", "creator"]:
        return
    
    if new_status != "member":
        return
    
    user = update.chat_member.new_chat_member.user
    user_id = user.id
    
    await context.bot.send_message(
        chat_id=GROUP_ID,
        text=f"👋 Добро пожаловать, {user.mention_html()}! 📩 Я отправил правила в личку. ⏱ У тебя 60 секунд!",
        parse_mode="HTML"
    )
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=RULES_TEXT,
            reply_markup=get_rules_keyboard(),
            parse_mode="HTML"
        )
        
        pending_users[user_id] = {
            "joined_at": datetime.now(),
            "username": user.full_name,
            "user": user
        }
        
        asyncio.create_task(kick_if_no_response(context, user_id))
        
    except Exception as e:
        logger.error(f"Не удалось отправить правила {user_id}: {e}")
        await context.bot.send_message(
            chat_id=GROUP_ID,
            text=f"⚠️ {user.mention_html()}, напиши мне /start в личку.",
            parse_mode="HTML"
        )

async def kick_if_no_response(context, user_id: int):
    await asyncio.sleep(60)
    
    if user_id in pending_users:
        try:
            pending_users.pop(user_id, {})
            await context.bot.ban_chat_member(GROUP_ID, user_id)
            await context.bot.unban_chat_member(GROUP_ID, user_id)
            await context.bot.send_message(
                chat_id=GROUP_ID,
                text=f"🚫 Пользователь исключен (не принял правила)."
            )
        except Exception as e:
            logger.error(f"Не удалось исключить {user_id}: {e}")

# ========== КНОПКИ ==========
async def accept_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    if user_id not in pending_users:
        await query.edit_message_text("Вы уже приняли правила!")
        return
    
    pending_users.pop(user_id, {})
    await query.edit_message_text("✅ Правила приняты! Добро пожаловать! 🎉")
    await context.bot.send_message(
        chat_id=GROUP_ID,
        text=f"✅ {query.from_user.mention_html()} принял правила!",
        parse_mode="HTML"
    )

async def decline_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    if user_id not in pending_users:
        await query.edit_message_text("Вы уже приняли или отклонили правила!")
        return
    
    pending_users.pop(user_id, {})
    
    try:
        await context.bot.ban_chat_member(GROUP_ID, user_id)
        await context.bot.unban_chat_member(GROUP_ID, user_id)
        await query.edit_message_text("❌ Вы отказались от правил и исключены.")
        await context.bot.send_message(
            chat_id=GROUP_ID,
            text=f"🚫 {query.from_user.mention_html()} отказался от правил.",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Ошибка при исключении {user_id}: {e}")

# ========== КОМАНДЫ ==========
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id in pending_users:
        await update.message.reply_text(
            text=RULES_TEXT,
            reply_markup=get_rules_keyboard(),
            parse_mode="HTML"
        )
    else:
        await update.message.reply_text(
            "👋 Привет! Я бот для проверки правил группы.\n\n"
            "Если вы новый участник, я отправлю вам правила в личные сообщения."
        )

async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        member = await context.bot.get_chat_member(GROUP_ID, update.effective_user.id)
        if member.status in ["member", "administrator", "creator"]:
            await update.message.reply_text(RULES_TEXT, parse_mode="HTML")
        else:
            await update.message.reply_text("❌ Вы не участник группы.")
    except Exception as e:
        await update.message.reply_text("❌ Ошибка. Проверьте настройки.")

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        member = await context.bot.get_chat_member(GROUP_ID, update.effective_user.id)
        if member.status not in ["administrator", "creator"]:
            await update.message.reply_text("❌ Только администраторы могут использовать эту команду.")
            return
    except:
        await update.message.reply_text("❌ Ошибка.")
        return
    
    count = len(pending_users)
    if count == 0:
        await update.message.reply_text("📊 Нет ожидающих.")
    else:
        users_list = "\n".join([f"• {data['username']}" for data in pending_users.values()])
        await update.message.reply_text(f"📊 Ожидают: {count}\n\n{users_list}")

# ========== АЛЬТЕРНАТИВНЫЙ ЗАПУСК (ЧЕРЕЗ ASYNCIO) ==========
async def run_bot():
    """Запуск бота через asyncio"""
    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(ChatMemberHandler(handle_new_member, ChatMemberHandler.CHAT_MEMBER))
    application.add_handler(CallbackQueryHandler(accept_rules, pattern="accept_rules"))
    application.add_handler(CallbackQueryHandler(decline_rules, pattern="decline_rules"))
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("rules", rules_command))
    application.add_handler(CommandHandler("stats", stats_command))
    
    logger.info("🚀 Бот запускается...")
    
    # Инициализация и запуск
    await application.initialize()
    await application.start()
    await application.updater.start_polling()
    
    logger.info("✅ Бот успешно запущен! Ожидаю новых участников...")
    
    # Держим бота активным
    try:
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        logger.info("⏹ Бот остановлен")
    finally:
        await application.updater.stop()
        await application.stop()
        await application.shutdown()

def main():
    """Главная функция"""
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        logger.info("⏹ Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"❌ Ошибка: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
