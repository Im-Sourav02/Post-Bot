from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardMarkup

from bot.keyboards import btn, inline_btn, markup, nav, url_btn_danger, url_btn_primary
from bot.services.media import LABELS


def link_rows(channel: dict, download_url: str | None) -> list[list]:
    """Row 1: Premium + Backup (blue, from channel settings). Row 2: Watch Now (red)."""
    rows = []
    top = []
    if channel.get("premium_url"):
        top.append(url_btn_primary("𝗣𝗥𝗘𝗠𝗜𝗨𝗠", channel["premium_url"]))
    if channel.get("backup_url"):
        top.append(url_btn_primary("𝗕𝗔𝗖𝗞-𝗨𝗣", channel["backup_url"]))
    if top:
        rows.append(top)
    if download_url:
        rows.append([url_btn_danger("𝗪𝗔𝗧𝗖𝗛 𝗡𝗢𝗪", download_url)])
    return rows


def post_markup(channel: dict, download_url: str | None, extra_rows=()) -> InlineKeyboardMarkup | None:
    rows = link_rows(channel, download_url) + [list(r) for r in extra_rows]
    return markup(rows) if rows else None


def _share_inline_button(post: dict, label: str = "📤 Share / Repost"):
    t = post["token"]
    if post.get("file_id") and post.get("status") != "draft":
        return inline_btn(label, query=t)
    return btn(label, "al", "ns")


def actions(post: dict, bot_username: str = "") -> InlineKeyboardMarkup:
    """Buttons under 'Post sent to channel!' and the shared-post screen."""
    t = post["token"]
    chat = post["channel_id"]
    return markup([
        [_share_inline_button(post)],
        [btn("🔀 Resend to Channel", "rs", "ra", t, 0)],
        [btn("🔁 Resend identical post", "rs", "ia", t, 0)],
        [btn("✈️ New post in channel", "npc", chat, style=ButtonStyle.SUCCESS)],
        [btn("✏️ Edit post", "ed", t)],
        nav(f"ml:{chat}:a:0"),
    ])


def edit_panel(post: dict, channel: dict | None) -> InlineKeyboardMarkup:
    t = post["token"]
    label = LABELS.get(post.get("media_type"), "Media")
    rows = [
        [btn(f"🖼 {label}", "em", t), btn("👀 See", "sv", t, "m")],
        [btn("🔤 Caption", "ec", t), btn("👀 See", "sv", t, "c")],
        [btn("⌨️ Buttons", "eb", t), btn("👀 See", "sv", t, "b")],
        [btn("🗑 Schedule deletion", "sd", t, style=ButtonStyle.DANGER)],
    ]
    if post.get("status") == "scheduled":
        rows.append([btn("📤 Send Now", "sn", t, style=ButtonStyle.SUCCESS)])
    rows += [
        [btn("🔀 Resend to Channel", "rs", "re", t, 0)],
        [_share_inline_button(post)],
        nav(f"ml:{post['channel_id']}:a:0"),
    ]
    return markup(rows)
