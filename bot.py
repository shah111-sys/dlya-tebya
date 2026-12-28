import asyncio, logging, os, random

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message)

bot = Bot(os.environ["BOT_TOKEN"])
dp = Dispatcher()
spamming = set()
muted = set()  # чаты с мутом
seen = {}  # чат -> номера сообщений, увиденных после запуска


def remember(m: Message):
    seen.setdefault(m.chat.id, {})[m.message_id] = None


async def delete(m: Message, ids: list):
    for i in range(0, len(ids), 100):  # не больше 100 за запрос
        await bot.delete_business_messages(
            business_connection_id=m.business_connection_id,
            message_ids=ids[i:i + 100])
        for message_id in ids[i:i + 100]:
            seen.get(m.chat.id, {}).pop(message_id, None)


def love_frames():
    shape = [".........", "..##.##..", ".#######.", ".#######.",
             "..#####..", "...###...", "....#....", "........."]

    def draw(color):
        return "\n".join(
            "".join(color() if c == "#" else "🤍" for c in row) for row in shape)

    colors = ["🧡", "💛", "💚", "💙", "💜", "❤️"]
    for _ in range(5):  # разноцветное сердце
        yield draw(lambda: random.choice(colors))
    yield draw(lambda: "❤️")
    yield "\n".join(["❤️" * 9] * 8)  # всё красное
    for size in (7, 6, 4, 2):  # уменьшается
        yield "\n".join(["❤️" * size] * size)
    yield "I ❤️"


async def edit(m: Message, text: str, markup=None):
    await bot.edit_message_text(
        text=text[:4096], chat_id=m.chat.id, message_id=m.message_id,
        business_connection_id=m.business_connection_id,
        reply_markup=markup)


@dp.business_message()
async def on_message(m: Message):
    remember(m)
    if m.chat.id in muted:
        conn = await bot.get_business_connection(m.business_connection_id)
        if m.from_user.id != conn.user.id:
            try:
                await delete(m, [m.message_id])
            except TelegramAPIError as e:
                muted.discard(m.chat.id)
                await bot.send_message(conn.user_chat_id, f"Мут выключен: {e}")
            return
    if not m.text or not m.text.startswith((".", "/")):
        return
    # команды выполняются только от владельца аккаунта
    conn = await bot.get_business_connection(m.business_connection_id)
    if m.from_user.id != conn.user.id:
        return

    cmd, _, arg = m.text.partition(" ")
    cmd = "." + cmd[1:]

    if cmd in (".mute", ".unmute"):
        if cmd == ".mute":
            muted.add(m.chat.id)
            text = "🔇 Мут включен\n\nСообщения будут удаляться."
            markup = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="Размут", callback_data="unmute")]])
        else:
            muted.discard(m.chat.id)
            text = "🔊 Можно говорить"
            markup = None
        try:
            await edit(m, text, markup)  # команда превращается в надпись
        except TelegramAPIError as e:
            await bot.send_message(conn.user_chat_id, f"Ошибка {cmd}: {e}")
        return

    if cmd in (".clear", ".delete", ".info"):
        try:
            history = [i for i in seen[m.chat.id] if i != m.message_id]
            if cmd == ".clear" and arg.isdecimal() and int(arg) > 0:
                await delete(m, history[-int(arg):] + [m.message_id])
            elif cmd == ".delete" and arg == "да":
                await delete(m, history + [m.message_id])
            elif cmd == ".info":
                chat = m.chat
                await bot.send_message(  # только тебе, в чат с ботом
                    conn.user_chat_id,
                    f"Имя: {chat.full_name}\nUsername: @{chat.username or '—'}\n"
                    f"ID: {chat.id}\nСообщений с запуска: {len(history)}")
                await delete(m, [m.message_id])
        except TelegramAPIError as e:
            await bot.send_message(conn.user_chat_id, f"Ошибка {cmd}: {e}")
        return

    if cmd == ".type" and arg:
        text = arg[:60]
        for i in range(1, len(text) + 1):
            if text[i - 1] == " ":
                continue
            await edit(m, text[:i] + ("▌" if i < len(text) else ""))
            await asyncio.sleep(0.4)
    elif cmd == ".help":
        await edit(m, ".type текст — печать по буквам\n"
                      ".love — анимация сердца\n"
                      ".count 5 — отсчёт (до 10)\n"
                      ".spam 5 текст — повтор (до 150)\n"
                      ".stop — остановить повтор\n"
                      ".clear 10 — удалить 10 сообщений\n"
                      ".delete да — удалить всё увиденное ботом\n"
                      ".info — инфо о собеседнике\n"
                      ".mute — мут (снять: .unmute)")
    elif cmd == ".count" and arg.isdecimal() and int(arg) > 0:
        for i in range(min(int(arg), 10), 0, -1):
            await edit(m, str(i))
            await asyncio.sleep(1)
        await edit(m, "🚀 Поехали!")
    elif cmd == ".love":
        for frame in love_frames():
            await edit(m, frame)
            await asyncio.sleep(0.5)
        await edit(m, f"I ❤️ YOU {arg}".strip())
    elif cmd == ".stop":
        spamming.discard(m.chat.id)
        try:
            await delete(m, [m.message_id])
        except TelegramAPIError as e:
            await bot.send_message(conn.user_chat_id, f"Ошибка {cmd}: {e}")
    elif cmd == ".spam":
        count, _, text = arg.partition(" ")
        chat = m.chat.id
        if count.isdecimal() and int(count) > 0 and text and chat not in spamming:
            spamming.add(chat)
            try:
                count = min(int(count), 150)
                await edit(m, text)  # сама команда становится первым сообщением
                left = count - 1
                while left > 0 and chat in spamming:
                    await asyncio.sleep(0.3)
                    if chat not in spamming:  # нажали .stop во время паузы
                        break
                    try:
                        sent = await bot.send_message(
                            chat, text[:4096],
                            business_connection_id=m.business_connection_id)
                    except TelegramRetryAfter as e:  # Telegram просит подождать
                        await asyncio.sleep(e.retry_after)
                        continue
                    remember(sent)
                    left -= 1
            finally:
                spamming.discard(chat)


@dp.callback_query(lambda c: c.data == "unmute")
async def on_unmute(c: CallbackQuery):
    m = c.message
    if not isinstance(m, Message) or not m.business_connection_id:
        await c.answer("Напиши .unmute")
        return
    conn = await bot.get_business_connection(m.business_connection_id)
    if c.from_user.id != conn.user.id:  # собеседник не может снять мут
        await c.answer("Эта кнопка не для тебя")
        return
    muted.discard(m.chat.id)
    await edit(m, "🔊 Мут выключен")
    await c.answer()


async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


asyncio.run(main())
