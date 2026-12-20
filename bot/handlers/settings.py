"""Flow 3: per-channel settings — signature, backup link, premium link, forwarding."""
from pyrogram import Client
from pyrogram.enums import ButtonStyle
from pyrogram.types import CallbackQuery, Message

from bot import config
from bot.db import channels, states
from bot.handlers.router import callback, step
from bot.keyboards import btn, channel_grid, markup, nav, only_nav
from bot.services import ui
from bot.services.formatting import esc, html_message_html, normalize_url, sc, sc_html, tg_len

PICK_TEXT = sc_html("⚙️ <b>Select the channel you want to edit the settings for:</b>")
OPTIONS = {
    "sig": (sc("✍️ Signature"), "signature",
            sc("The signature is added at the end of every post caption in this channel.")),
    "bak": (sc("🗂 Backup"), "backup_url",
            sc("Link of the 📁 Backup button (first row, next to 💎 Premium).")),
    "pre": (sc("⭐ Premium"), "premium_url",
            sc("Link of the 💎 Premium button (first row, next to 📁 Backup).")),
}


async def show_picker(client: Client, chat_id: int, page: int = 0, cq_msg: Message | None = None) -> None:
    chs = await channels.list_all()
    if not chs:
        await ui.show(client, chat_id, sc_html("📭 No channels yet.\nThe owner can add one with /addchannel."),
                      only_nav("menu"), cq_msg=cq_msg)
        return
    await ui.show(client, chat_id, PICK_TEXT, channel_grid(chs, page, "stc", "st", "menu"), cq_msg=cq_msg)


async def settings_cmd(client: Client, msg: Message) -> None:
    await states.clear(msg.from_user.id)
    await show_picker(client, msg.chat.id)


@callback("st")
async def pick_cb(client: Client, cq: CallbackQuery, args: list[str]):
    await show_picker(client, cq.message.chat.id, int(args[0]) if args else 0, cq_msg=cq.message)


@callback("stc")
async def channel_cb(client: Client, cq: CallbackQuery, args: list[str]):
    chat = int(args[0])
    channel = await channels.get(chat)
    if not channel:
        return sc("📢 This channel no longer exists."), True
    text = (
        sc_html("⚙️ <b>Post Settings for ") + f"{esc(channel['title'])}</b>\n"
        + sc("Select the option you want to change..")
    )
    kb = markup([
        [btn("✍️ Signature", "so", chat, "sig"), btn("🗂 Backup", "so", chat, "bak")],
        [btn("⭐ Premium", "so", chat, "pre"), btn("↪️ Forwarding", "so", chat, "fwd")],
        nav("st:0"),
    ])
    await ui.show(client, cq.message.chat.id, text, kb, cq_msg=cq.message)


def _option_screen(channel: dict, key: str) -> tuple[str, object]:
    chat = channel["tg_chat_id"]
    title = esc(channel["title"])
    back = nav(f"stc:{chat}")
    if key == "fwd":
        protected = bool(channel.get("protect_content"))
        state = sc_html(
            "🚫 <b>Restricted</b> — posts are sent with protected content, members can't forward or save them."
            if protected else
            "✅ <b>Allowed</b> — members can forward and save posts."
        )
        text = (
            sc_html("↪️ <b>Forwarding for ") + f"{title}</b>\n\n{state}\n\n"
            + sc("Applies to posts sent from now on.")
        )
        toggle = (
            btn("✅ Allow forwarding", "sf", chat, style=ButtonStyle.SUCCESS)
            if protected
            else btn("🚫 Restrict forwarding", "sf", chat, style=ButtonStyle.DANGER)
        )
        return text, markup([[toggle], back])

    label, field, about = OPTIONS[key]
    value = channel.get(field)
    unset_text = sc_html("<i>— not set —</i>")
    if key == "sig":
        shown = value or unset_text
    else:
        shown = esc(value) if value else unset_text
    text = (
        f"{label} <b>{sc('for')} {title}</b>\n\n{about}\n\n"
        + sc_html("<b>Current value:</b>\n") + shown
    )
    if value:
        rows = [[btn("✏️ Edit", "ss", chat, key), btn("🗑 Remove", "sr", chat, key, style=ButtonStyle.DANGER)]]
    else:
        rows = [[btn("➕ Set", "ss", chat, key, style=ButtonStyle.SUCCESS)]]
    return text, markup([*rows, back])


@callback("so")
async def option_cb(client: Client, cq: CallbackQuery, args: list[str]):
    channel = await channels.get(int(args[0]))
    if not channel:
        return sc("📢 This channel no longer exists."), True
    text, kb = _option_screen(channel, args[1])
    await ui.show(client, cq.message.chat.id, text, kb, cq_msg=cq.message)


@callback("ss")
async def set_cb(client: Client, cq: CallbackQuery, args: list[str]):
    chat, key = int(args[0]), args[1]
    channel = await channels.get(chat)
    if not channel or key not in OPTIONS:
        return sc("📢 This channel no longer exists."), True
    label = OPTIONS[key][0]
    title = esc(channel["title"])
    if key == "sig":
        text = (
            f"{label}\n\n" + sc("Send the new signature for ") + f"<b>{title}</b>.\n"
            + sc_html(
                "Formatting (bold, links, etc.) is kept, and you can also type HTML, e.g. "
                "<code>&lt;b&gt;Join&lt;/b&gt; &lt;a href=\"https://t.me/SomeChannel\"&gt;here&lt;/a&gt;</code>"
            )
        )
    else:
        text = (
            f"{label}\n\n" + sc("Send the new link for ") + f"<b>{title}</b>.\n"
            + sc_html("Example: <code>https://t.me/SomeChannel</code>")
        )
    m = await ui.show(client, cq.message.chat.id, text, only_nav(f"so:{chat}:{key}"), cq_msg=cq.message)
    await states.set(cq.from_user.id, "set_value", {"chat": chat, "key": key, "msg": m.id})


@step("set_value")
async def set_value_step(client: Client, msg: Message, state: dict) -> None:
    data = state["data"]
    chat, key = data["chat"], data["key"]
    uid = msg.from_user.id
    channel = await channels.get(chat)
    if not channel:
        await states.clear(uid)
        await msg.reply(sc("📢 This channel no longer exists."))
        return
    field = OPTIONS[key][1]
    if key == "sig":
        value = await html_message_html(msg)
        error = None
        if value is None:
            error = sc("❌ Couldn't read the HTML in that signature. Check the tags and send it again.")
        elif not (value := value.strip()):
            error = sc("✍️ Please send the signature as text.")
        elif tg_len(value) > config.CAPTION_LIMIT - 2:
            error = sc(f"⚠️ The signature is too long ({tg_len(value)} characters). Please send a shorter one.")
    else:
        value = normalize_url(msg.text)
        error = None if value else sc_html(
            "❌ That doesn't look like a valid link. "
            "Send a URL such as <code>https://t.me/SomeChannel</code>."
        )
    if error:
        m = await ui.respond(client, msg.chat.id, error, only_nav(f"so:{chat}:{key}"), previous=data.get("msg"))
        await states.set(uid, "set_value", {**data, "msg": m.id})
        return
    await channels.set_fields(chat, **{field: value})
    await states.clear(uid)
    text, kb = _option_screen(await channels.get(chat), key)
    await ui.respond(client, msg.chat.id, sc("✅ Saved.\n\n") + text, kb, previous=data.get("msg"))


@callback("sr")
async def remove_cb(client: Client, cq: CallbackQuery, args: list[str]):
    chat, key = int(args[0]), args[1]
    if key not in OPTIONS or not await channels.get(chat):
        return sc("📢 This channel no longer exists."), True
    await channels.set_fields(chat, **{OPTIONS[key][1]: "" if key == "sig" else None})
    text, kb = _option_screen(await channels.get(chat), key)
    await ui.show(client, cq.message.chat.id, text, kb, cq_msg=cq.message)
    return sc("🗑 Removed.")


@callback("sf")
async def toggle_forwarding_cb(client: Client, cq: CallbackQuery, args: list[str]):
    chat = int(args[0])
    channel = await channels.get(chat)
    if not channel:
        return sc("📢 This channel no longer exists."), True
    await channels.set_fields(chat, protect_content=not channel.get("protect_content"))
    text, kb = _option_screen(await channels.get(chat), "fwd")
    await ui.show(client, cq.message.chat.id, text, kb, cq_msg=cq.message)
    return sc("✅ Updated.")
