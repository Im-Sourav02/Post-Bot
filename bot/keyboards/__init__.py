from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, SwitchInlineQueryChosenChat

from bot import config
from bot.services.formatting import to_sans_bold

NUMBERS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]


def cb(*parts) -> str:
    data = ":".join(str(p) for p in parts)
    if len(data.encode()) > 64:
        raise ValueError(f"callback_data too long ({len(data.encode())} bytes): {data}")
    return data


def btn(text: str, *parts, style: ButtonStyle = ButtonStyle.PRIMARY) -> InlineKeyboardButton:
    """Callback button styled in Sans-Serif Bold; defaults to blue (Primary)."""
    return InlineKeyboardButton(to_sans_bold(text), callback_data=cb(*parts), style=style)


def url_btn(text: str, link: str, style: ButtonStyle = ButtonStyle.PRIMARY) -> InlineKeyboardButton:
    """URL button styled in Sans-Serif Bold; defaults to blue (Primary)."""
    return InlineKeyboardButton(to_sans_bold(text), url=link, style=style)


def url_btn_primary(text: str, link: str) -> InlineKeyboardButton:
    """Blue URL button (Kurigram ButtonStyle.PRIMARY)."""
    return url_btn(text, link, style=ButtonStyle.PRIMARY)


def url_btn_danger(text: str, link: str) -> InlineKeyboardButton:
    """Red URL button (Kurigram ButtonStyle.DANGER)."""
    return url_btn(text, link, style=ButtonStyle.DANGER)


def url_btn_success(text: str, link: str) -> InlineKeyboardButton:
    """Green URL button (Kurigram ButtonStyle.SUCCESS)."""
    return url_btn(text, link, style=ButtonStyle.SUCCESS)


def inline_btn(
    text: str,
    query: str = "",
    style: ButtonStyle = ButtonStyle.PRIMARY,
    *,
    allow_user_chats: bool = True,
    allow_bot_chats: bool = False,
    allow_group_chats: bool = True,
    allow_channel_chats: bool = True,
) -> InlineKeyboardButton:
    """Switch-inline button opening Telegram's chat picker for users, groups, and channels."""
    return InlineKeyboardButton(
        to_sans_bold(text),
        switch_inline_query_chosen_chat=SwitchInlineQueryChosenChat(
            query=query,
            allow_user_chats=allow_user_chats,
            allow_bot_chats=allow_bot_chats,
            allow_group_chats=allow_group_chats,
            allow_channel_chats=allow_channel_chats,
        ),
        style=style,
    )


def markup(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([list(r) for r in rows if r])


def nav(back: str) -> list[InlineKeyboardButton]:
    return [btn("🏠 Menu", "menu"), btn("🔙 Back", back)]


def main_menu() -> InlineKeyboardMarkup:
    return markup([
        [btn("📂 My Posts", "mp", 0), btn("✈️ New Post", "np", 0, style=ButtonStyle.SUCCESS)],
        [btn("⚙️ Settings", "st", 0)],
    ])


def only_nav(back: str) -> InlineKeyboardMarkup:
    return markup([nav(back)])


def _short(title: str, limit: int = 28) -> str:
    title = title or "Untitled"
    return title if len(title) <= limit else title[: limit - 1] + "…"


def channel_grid(
    channels: list[dict],
    page: int,
    select_prefix: str,
    page_prefix: str,
    back: str,
    extra_rows=(),
) -> InlineKeyboardMarkup:
    """2-column channel picker: buttons '📢 {title}', paginated, plus optional extra_rows and Menu/Back."""
    per_page = config.CHANNELS_PER_PAGE
    pages = max(1, -(-len(channels) // per_page))
    page = min(max(page, 0), pages - 1)
    chunk = channels[page * per_page:(page + 1) * per_page]
    rows = []
    for i in range(0, len(chunk), 2):
        rows.append([
            btn(f"📢 {_short(ch['title'])}", select_prefix, ch["tg_chat_id"]) for ch in chunk[i:i + 2]
        ])
    if pages > 1:
        rows.append([
            btn("⬅️", page_prefix, page - 1) if page > 0 else btn("🚫", "noop", style=ButtonStyle.DEFAULT),
            btn(f"{page + 1}/{pages}", "noop", style=ButtonStyle.DEFAULT),
            btn("➡️", page_prefix, page + 1) if page < pages - 1 else btn("🚫", "noop", style=ButtonStyle.DEFAULT),
        ])
    for row in extra_rows:
        rows.append(list(row))
    rows.append(nav(back))
    return markup(rows)
