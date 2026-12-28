import asyncio, logging, os, random

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import Message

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
        for i, temp in enumerate((37, 45, 58, 70, 85, 99, 120), 1):
            yield (f"📱 Телефон перегревается!\n🌡 {temp}°C\n"
                   + "🔥" * i)
        for _ in range(2):
            yield "🔥🔥🔥🔥🔥\n🔥🔥📱🔥🔥\n🔥🔥🔥🔥🔥"
            yield "💨🔥💨🔥💨\n🔥💨📱💨🔥\n🔥🔥🔥🔥🔥"
        yield "🧯 Пшшш...\n💨📱💨"
        yield "📱 Выжил! Горячий, как свежая самса 😎"
    elif cmd == ".rain":
        drops = []
        for i in range(12):
            new = "".join(random.choice(["💧", "▫️", "▫️"]) for _ in range(8))
            drops = [new] + drops[:5]
            rows = drops + ["▫️" * 8] * (6 - len(drops))
            yield "\n".join(["☁️" * 8] + rows)
        yield f"🌧 {text}".strip()
    elif cmd == ".hack":
        # выдуманный «киношный» код: он ничего не делает, это просто текст
        lines = [
            "> import matrix", "> target = Matrix()", "> target.connect()",
            "[OK] соединение установлено", "> for key in range(9999):",
            ">     decrypt(key)", "[OK] ключ 0xA7F3 найден",
            "> firewall.disable()", "[!!] защита отключена",
            "> memes = scan('мемы')", "> download(memes)",
            "[##########] 100%", "> sys.exit('готово')"]
        for i in range(1, len(lines) + 1):
            yield "\n".join(lines[max(0, i - 6):i]) + "\n▌"
        yield ("✅ ВЗЛОМ ЗАВЕРШЁН 😎\n"
               "Найдено: мемов 9999, носков без пары 7, сделанной домашки 0")
    elif cmd == ".night":
        sky = ["⬛⬛⭐⬛⬛⬛🌙⬛",
               "⬛⬛⬛⬛✨⬛⬛⬛",
               "✨⬛⬛⬛⬛⬛⬛⭐"]
        city = ["⬛🏢⬛⬛🏙⬛🏢⬛",
                "🏢🏢🏬🏠🏢🏨🏢🏠"]
        empty = "⬛" * 8
        for i in range(1, len(sky) + 1):  # сначала небо, потом город
            yield "\n".join(sky[:i] + [empty] * (5 - i))
        yield "\n".join(sky + [empty, city[1]])
        picture = "\n".join(sky + city)
        yield picture
        caption = text or "Спокойной ночи"
        yield f"{picture}\n{caption} 🌙"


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
                      ".count 5 — отсчёт (до 30)\n"
                      ".spam 5 текст — повтор (до 100)\n"
                      ".stop — остановить повтор\n"
                      ".clear 10 — удалить 10 сообщений\n"
                      ".delete да — удалить всё увиденное ботом\n"
                      ".info — инфо о собеседнике\n"
                      ".autodelete — автоудаление (выкл: .autodelete выкл)")
    elif cmd == ".count" and arg.isdecimal() and int(arg) > 0:
        for i in range(min(int(arg), 30), 0, -1):
            await edit(m, str(i))
            await asyncio.sleep(1)
        await edit(m, "🚀 Поехали!")
    elif cmd in (".fire", ".rain", ".hack", ".night"):
        for frame in effect_frames(cmd, arg[:100]):
            await edit(m, frame)
            await asyncio.sleep(0.6)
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
                count = min(int(count), 100)
                await edit(m, text)  # сама команда становится первым сообщением
                left = count - 1
                while left > 0 and chat in spamming:
                    await asyncio.sleep(0.6)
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


async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


asyncio.run(main())
