import asyncio
import aiohttp
import yt_dlp
from pyrogram import Client, filters
from pyrogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
)
from pytgcalls import PyTgCalls
from pytgcalls.types import MediaStream

import config
from database import add_served_chat, get_served_chats_count

bot = Client(
    "MusicBot",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN,
)

assistant = Client(
    "MusicAssistant",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    session_string=config.STRING_SESSION,
)

call_py = PyTgCalls(assistant)
queues = {}  # {chat_id: [{"title": str, "url": str, "by": str}]}


def get_control_buttons():
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⏸ Pause", callback_data="vc_pause"),
                InlineKeyboardButton("▶️ Resume", callback_data="vc_resume"),
            ],
            [
                InlineKeyboardButton("⏭ Skip", callback_data="vc_skip"),
                InlineKeyboardButton("⏹ Stop / End", callback_data="vc_stop"),
            ],
        ]
    )


def yt_search_sync(query: str):
    ydl_opts = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": True,
        "default_search": "ytsearch1",
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(query, download=False)
        if "entries" in info and len(info["entries"]) > 0:
            video = info["entries"][0]
            return video.get("title", query), video.get("url")
    return None, None


async def fetch_song(query: str):
    """Pehle ArtistBots API try karega, fail hone par YouTube fallback use karega."""
    endpoint = f"{config.ARTISTBOTS_API_URL}/song"
    params = {"query": query, "api_key": config.ARTISTBOTS_KEY}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(endpoint, params=params, timeout=10) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    stream_url = data.get("stream_url") or data.get("url") or data.get("link")
                    title = data.get("title", query)
                    if stream_url:
                        return title, stream_url
    except Exception:
        pass

    # Fallback: yt-dlp
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, yt_search_sync, query)


async def play_next(chat_id: int):
    if chat_id in queues and len(queues[chat_id]) > 0:
        queues[chat_id].pop(0)
        if len(queues[chat_id]) > 0:
            next_song = queues[chat_id][0]
            await call_py.play(chat_id, MediaStream(next_song["url"]))
            await bot.send_message(
                chat_id,
                f"▶️ **Now Playing:** {next_song['title']}\n👤 **Requested by:** {next_song['by']}",
                reply_markup=get_control_buttons(),
            )
            return
    queues.pop(chat_id, None)
    try:
        await call_py.leave_call(chat_id)
    except Exception:
        pass


@call_py.on_update()
async def stream_end_handler(_, update):
    if "StreamEnded" in type(update).__name__:
        await play_next(update.chat_id)


@bot.on_message(filters.command("start"))
async def start_cmd(_, message: Message):
    await add_served_chat(message.chat.id)
    await message.reply_text(
        "🎵 **Music Bot Active!**\n\n"
        "**Commands:**\n"
        "• `/play <song name>` - VC mein gaana chalayein\n"
        "• `/pause` - Gaana pause karein\n"
        "• `/resume` - Gaana resume karein\n"
        "• `/skip` - Agla gaana chalayein\n"
        "• `/stop` ya `/end` - VC band karein\n"
        "• `/stats` - Bot stats (Owner only)"
    )


@bot.on_message(filters.command("play") & filters.group)
async def play_cmd(_, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("❌ Gaane ka naam likhein! Example: `/play Kesariya`")

    chat_id = message.chat.id
    await add_served_chat(chat_id)
    query = message.text.split(None, 1)[1]
    requester = message.from_user.mention if message.from_user else "Admin"
    msg = await message.reply_text("🔎 **Searching...**")

    title, stream_url = await fetch_song(query)
    if not stream_url:
        return await msg.edit("❌ Gaana nahi mila. Koi doosra naam try karein.")

    if chat_id not in queues:
        queues[chat_id] = []

    queues[chat_id].append({"title": title, "url": stream_url, "by": requester})

    if len(queues[chat_id]) == 1:
        try:
            await call_py.play(chat_id, MediaStream(stream_url))
            await msg.edit(
                f"▶️ **Now Playing:** {title}\n👤 **Requested by:** {requester}",
                reply_markup=get_control_buttons(),
            )
        except Exception as e:
            queues[chat_id].clear()
            await msg.edit(
                f"❌ **Error:** `{e}`\n*(Check karein ki Assistant group mein hai aur Voice Chat on hai)*"
            )
    else:
        await msg.edit(
            f"➕ **Added to Queue (#{len(queues[chat_id])}):** {title}\n👤 **Requested by:** {requester}",
            reply_markup=get_control_buttons(),
        )


@bot.on_message(filters.command("pause") & filters.group)
async def pause_cmd(_, message: Message):
    await call_py.pause_stream(message.chat.id)
    await message.reply_text("⏸ **Stream Paused.**", reply_markup=get_control_buttons())


@bot.on_message(filters.command("resume") & filters.group)
async def resume_cmd(_, message: Message):
    await call_py.resume_stream(message.chat.id)
    await message.reply_text("▶️ **Stream Resumed.**", reply_markup=get_control_buttons())


@bot.on_message(filters.command("skip") & filters.group)
async def skip_cmd(_, message: Message):
    await message.reply_text("⏭ **Skipping track...**")
    await play_next(message.chat.id)


@bot.on_message(filters.command(["stop", "end"]) & filters.group)
async def stop_cmd(_, message: Message):
    chat_id = message.chat.id
    queues.pop(chat_id, None)
    try:
        await call_py.leave_call(chat_id)
    except Exception:
        pass
    await message.reply_text("⏹ **Stopped and left Voice Chat.**")


@bot.on_callback_query(filters.regex("^vc_"))
async def vc_button_handler(_, query: CallbackQuery):
    chat_id = query.message.chat.id
    user = query.from_user.mention
    action = query.data

    try:
        if action == "vc_pause":
            await call_py.pause_stream(chat_id)
            await query.answer("⏸ Paused!")
            await query.message.reply_text(f"⏸ **Paused by {user}**", reply_markup=get_control_buttons())

        elif action == "vc_resume":
            await call_py.resume_stream(chat_id)
            await query.answer("▶️ Resumed!")
            await query.message.reply_text(f"▶️ **Resumed by {user}**", reply_markup=get_control_buttons())

        elif action == "vc_skip":
            await query.answer("⏭ Skipping...")
            await query.message.reply_text(f"⏭ **Skipped by {user}**")
            await play_next(chat_id)

        elif action == "vc_stop":
            queues.pop(chat_id, None)
            try:
                await call_py.leave_call(chat_id)
            except Exception:
                pass
            await query.answer("⏹ Stopped!")
            await query.message.edit_text(f"⏹ **Music Stopped & VC Ended by {user}**")

    except Exception as e:
        await query.answer(f"Error: {e}", show_alert=True)


@bot.on_message(filters.command("stats") & filters.user(config.OWNER_ID))
async def stats_cmd(_, message: Message):
    total_chats = await get_served_chats_count()
    await message.reply_text(f"📊 **Total Served Chats:** `{total_chats}`")


async def main():
    await bot.start()
    await assistant.start()
    await call_py.start()
    if config.LOGGER_ID:
        try:
            await bot.send_message(config.LOGGER_ID, "✅ **Music Bot Started Successfully!**")
        except Exception:
            pass
    print("Music Bot is running...")
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
