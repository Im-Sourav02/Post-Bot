"""Texts for screens that are shown from several places."""
from bot import config
from bot.services.formatting import esc, sc, sc_html
from bot.services.links import message_link, share_link
from bot.services.timeutil import fmt

WELCOME = sc_html(
    "Hey {username}, 👋 Welcome to the <b>Infinix Syndicate Post Bot!</b>\n\n"
    "I'm a Post Bot built exclusively for Infinix Syndicate, designed to help you share your posts "
    "quickly and easily.\n\n"
    'Tap "New Post" below to get started and send your post.'
)

DATE_PROMPT = sc_html(
    "🕒 Send the date and time {what} in this format:\n"
    "<code>DD/MM/YYYY HH:MM</code>\n\n"
    "🌍 Timezone: <b>{tz}</b>\n"
    "🕰 Now: <code>{now}</code>"
)


def date_prompt(what: str, now: str) -> str:
    return DATE_PROMPT.format(what=sc_html(what), tz=esc(config.TIMEZONE), now=now)


def status_line(post: dict) -> str:
    status = post.get("status")
    if status == "sent":
        return sc(f"✅ Sent on {fmt(post.get('sent_at'))}")
    if status == "scheduled":
        return sc(f"🗓 Scheduled for {fmt(post.get('send_at'))}")
    if status == "deleted":
        return sc("🗑 Deleted")
    if status == "cancelled":
        return sc("❌ Cancelled") + (f" ({esc(post['last_error'])})" if post.get("last_error") else "")
    if status in ("sending", "deleting"):
        return sc("⏳ In progress...")
    return sc("📝 Draft")


def post_sent(post: dict, channel: dict | None, bot_username: str, header: str | None = None) -> str:
    title = esc(channel["title"]) if channel else sc("removed channel")
    if header is None:
        if post.get("status") == "scheduled":
            header = (
                sc_html("🗓 <b>Post scheduled!</b>\n📢 ")
                + f"{title} • {fmt(post.get('send_at'))} ({esc(config.TIMEZONE)})"
            )
        else:
            header = sc_html("✅ <b>Post sent to channel!</b>\n📢 ") + title
    lines = [header]
    if post.get("delete_at"):
        lines.append(sc(f"🗑 Will be deleted on {fmt(post['delete_at'])}"))
    elif post.get("delete_delay"):
        lines.append(sc(f"🗑 Will be deleted {_duration(post['delete_delay'])} after sending"))
    link = share_link(bot_username, post["token"]).removeprefix("https://")
    lines.append(
        sc_html(
            "\n• Press 'Share / Repost' to share or repost this post inline to any chat or channel\n"
            "• Press 'Resend to Channel' to send this post to another managed channel\n"
            "• Press 'Resend identical post' to send it to other channels with the same settings "
            "(sending schedule and/or deletion schedule)\n"
            "• Through this link you can make other users use this post: "
        ) + link
    )
    return "\n".join(lines)


def edit_panel(post: dict, channel: dict | None, bot_username: str) -> str:
    link = message_link(channel, post.get("message_id")) if post.get("status") == "sent" else None
    title = esc(channel["title"]) if channel else sc("removed channel")
    s_link = share_link(bot_username, post["token"]).removeprefix("https://")
    lines = [
        sc_html("📩 <b>Select what you want to edit</b>\n"),
        sc_html("📢 Channel: ") + title,
        sc_html("📌 Status: ") + status_line(post),
    ]
    if post.get("delete_at") and post.get("status") in ("sent", "scheduled"):
        lines.append(sc(f"🗑 Deletion: {fmt(post['delete_at'])}"))
    lines += [
        "",
        sc_html("<b>Share link:</b> ") + s_link,
        sc_html("<b>Message link:</b> ") + (link or sc("— (not sent yet)")),
    ]
    return "\n".join(lines)


def _duration(seconds: int) -> str:
    seconds = int(seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = [f"{days}d" if days else "", f"{hours}h" if hours else "", f"{minutes}m" if minutes else ""]
    return " ".join(p for p in parts if p) or f"{seconds}s"
