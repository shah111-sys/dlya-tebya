import asyncio, logging, os, random

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.types import FSInputFile, Message

bot = Bot(os.environ["BOT_TOKEN"])
dp = Dispatcher()
spamming = set()
autodelete = set()  # чаты с автоудалением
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


def effect_frames(cmd: str, text: str):
    if cmd == ".fire":
        for i in list(range(1, 8)) + list(range(6, 0, -1)):
            yield "🔥" * i
        yield f"🔥 {text or 'Огонь!'} 🔥"
    elif cmd == ".rain":
        drops = []
        for i in range(12):
            new = "".join(random.choice(["❤️", "▫️", "▫️"]) for _ in range(8))
            drops = [new] + drops[:5]
            yield "\n".join(drops + ["▫️" * 8] * (6 - len(drops)))
        yield f"❤️ {text}".strip()
    elif cmd == ".hack":
        for percent in range(0, 101, 10):
            bar = "█" * (percent // 10) + "░" * (10 - percent // 10)
            yield f"💻 Взлом... (шутка)\n{bar} {percent}%"
        yield "😄 Шутка! Никого не взломали"
    elif cmd == ".night":
        for frame in ("🌆", "🌇", "🌃", "🌙", "🌙 ✨", "✨ 🌙 ⭐️", "⭐️ ✨ 🌙 ✨ ⭐️"):
            yield frame
        yield f"🌙 {text or 'Спокойной ночи'} ✨"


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


async def edit(m: Message, text: str):
    await bot.edit_message_text(
        text=text[:4096], chat_id=m.chat.id, message_id=m.message_id,
        business_connection_id=m.business_connection_id)


@dp.business_message()
async def on_message(m: Message):
    remember(m)
    if m.chat.id in autodelete:
        conn = await bot.get_business_connection(m.business_connection_id)
        if m.from_user.id != conn.user.id:
            try:
                await delete(m, [m.message_id])
            except TelegramAPIError as e:
                autodelete.discard(m.chat.id)
                await bot.send_message(conn.user_chat_id, f"Автоудаление выключено: {e}")
            return
    if not m.text or not m.text.startswith((".", "/")):
        return
    # команды выполняются только от владельца аккаунта
    conn = await bot.get_business_connection(m.business_connection_id)
    if m.from_user.id != conn.user.id:
        return

    cmd, _, arg = m.text.partition(" ")
    cmd = "." + cmd[1:]

    if cmd == ".autodelete":
        if arg == "выкл":
            autodelete.discard(m.chat.id)
        else:
            autodelete.add(m.chat.id)
        try:
            await delete(m, [m.message_id])
        except TelegramAPIError as e:
            autodelete.discard(m.chat.id)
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
                      ".fire .rain .hack .night — эффекты\n"
                      ".me — фото из сердечек\n"
                      ".count 5 — отсчёт (до 10)\n"
                      ".spam 5 текст — повтор (до 30)\n"
                      ".clear 10 — удалить 10 сообщений\n"
                      ".delete да — удалить всё увиденное ботом\n"
                      ".info — инфо о собеседнике\n"
                      ".autodelete — автоудаление (выкл: .autodelete выкл)")
    elif cmd == ".count" and arg.isdecimal() and int(arg) > 0:
        for i in range(min(int(arg), 10), 0, -1):
            await edit(m, str(i))
            await asyncio.sleep(1)
        await edit(m, "🚀 Поехали!")
    elif cmd == ".me":
        sent = await bot.send_animation(
            m.chat.id, FSInputFile("eyes.mp4"),
            caption="Я обожаю и люблю твои глаза ❤️❤️❤️",
            business_connection_id=m.business_connection_id)
        remember(sent)
        try:
            await delete(m, [m.message_id])  # убрать саму команду
        except TelegramAPIError:
            pass
    elif cmd in (".fire", ".rain", ".hack", ".night"):
        for frame in effect_frames(cmd, arg[:100]):
            await edit(m, frame)
            await asyncio.sleep(0.6)
    elif cmd == ".love":
        for frame in love_frames():
            await edit(m, frame)
            await asyncio.sleep(0.5)
        await edit(m, f"I ❤️ YOU {arg}".strip())
    elif cmd == ".spam":
        count, _, text = arg.partition(" ")
        chat = m.chat.id
        if count.isdecimal() and int(count) > 0 and text and chat not in spamming:
            spamming.add(chat)
            try:
                count = min(int(count), 30)
                await edit(m, text)  # сама команда становится первым сообщением
                for _ in range(count - 1):
                    await asyncio.sleep(0.8)
                    sent = await bot.send_message(
                        chat, text[:4096],
                        business_connection_id=m.business_connection_id)
                    remember(sent)
            finally:
                spamming.discard(chat)


async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


asyncio.run(main())
