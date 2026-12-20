"""Inline mode support for sharing and reposting posts to any chat, group, or channel."""
import logging

from pyrogram import Client
from pyrogram.enums import ParseMode
from pyrogram.errors import RPCError
from pyrogram.types import (
    InlineQuery,
    InlineQueryResultCachedAnimation,
    InlineQueryResultCachedAudio,
    InlineQueryResultCachedDocument,
    InlineQueryResultCachedPhoto,
    InlineQueryResultCachedVideo,
    InlineQueryResultCachedVoice,
)

from bot.db import channels, posts
from bot.keyboards import posts as post_kb
from bot.services import media, poster
from bot.services.auth import is_authorized
from bot.services.errors import BAD_MEDIA, error_id, is_file_ref_expired
from bot.services.formatting import html_to_plain, snippet, to_sans_bold

log = logging.getLogger(__name__)

MAX_INLINE_RESULTS = 25


def build_result(post: dict, channel: dict | None, file_id_override: str | None = None):
    """Build a Kurigram InlineQueryResultCached* for a post, preserving caption, signature, and buttons."""
    media_type = post.get("media_type")
    file_id = file_id_override or post.get("file_id")
    if not media_type or not file_id:
        return None

    ch = channel or {}
    caption = poster.full_caption(post, ch)
    rm = post_kb.post_markup(ch, post.get("download_url"))
    title = snippet(post.get("caption_html"), words=8, max_chars=60)
    ch_title = ch.get("title") or "Channel"
    label = media.LABELS.get(media_type, "Media")
    status_tag = "Scheduled" if post.get("status") == posts.SCHEDULED else "Sent"
    desc = f"{ch_title} • {label} ({status_tag})"
    rid = post["token"]

    if media_type == "photo":
        return InlineQueryResultCachedPhoto(
            photo_file_id=file_id,
            id=rid,
            title=title,
            description=desc,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=rm,
        )
    if media_type == "video":
        return InlineQueryResultCachedVideo(
            video_file_id=file_id,
            title=title,
            id=rid,
            description=desc,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=rm,
        )
    if media_type == "animation":
        return InlineQueryResultCachedAnimation(
            animation_file_id=file_id,
            id=rid,
            title=title,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=rm,
        )
    if media_type == "document":
        return InlineQueryResultCachedDocument(
            document_file_id=file_id,
            title=title,
            id=rid,
            description=desc,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=rm,
        )
    if media_type == "audio":
        return InlineQueryResultCachedAudio(
            audio_file_id=file_id,
            id=rid,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=rm,
        )
    if media_type == "voice":
        return InlineQueryResultCachedVoice(
            voice_file_id=file_id,
            id=rid,
            title=title,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=rm,
        )
    return None


def _extract_token(raw_q: str) -> str:
    candidate = raw_q
    for prefix in ("post:", "share:", "repost:"):
        if candidate.lower().startswith(prefix):
            candidate = candidate[len(prefix):].strip()
            break
    return candidate


async def _answer_single(client: Client, iq: InlineQuery, post: dict) -> None:
    channel = await channels.get(post["channel_id"])
    result = build_result(post, channel)
    if result is None:
        await iq.answer([], cache_time=0, is_personal=True)
        return
    try:
        await iq.answer([result], cache_time=0, is_personal=True)
    except RPCError as e:
        if (is_file_ref_expired(e) or error_id(e) in BAD_MEDIA) and post.get("message_id"):
            fresh_id = await poster.refresh_file_id(client, post)
            if fresh_id:
                refreshed = build_result(post, channel, file_id_override=fresh_id)
                if refreshed is not None:
                    try:
                        await iq.answer([refreshed], cache_time=0, is_personal=True)
                        return
                    except RPCError:
                        pass
        log.warning("Inline answer for post %s failed: %s", post["token"], getattr(e, "ID", e))
        await iq.answer(
            [],
            cache_time=0,
            is_personal=True,
            switch_pm_text=to_sans_bold("Open Bot Menu"),
            switch_pm_parameter="start",
        )


async def on_inline_query(client: Client, iq: InlineQuery) -> None:
    if not await is_authorized(iq.from_user.id if iq.from_user else None):
        await iq.answer([], cache_time=0, is_personal=True)
        return

    raw_q = (iq.query or "").strip()
    token_candidate = _extract_token(raw_q)
    if token_candidate and " " not in token_candidate and len(token_candidate) <= 32:
        post = await posts.get(token_candidate)
        if post and post.get("file_id") and post.get("status") != posts.DRAFT:
            await _answer_single(client, iq, post)
            return

    recent = await posts.list_recent_active(limit=50)
    ch_map = {c["tg_chat_id"]: c for c in await channels.list_all()}
    needle = raw_q.lower()
    results = []
    for p in recent:
        ch = ch_map.get(p["channel_id"])
        if needle:
            haystack = f"{html_to_plain(p.get('caption_html'))} {(ch or {}).get('title', '')} {p['token']}".lower()
            if needle not in haystack:
                continue
        res = build_result(p, ch)
        if res is not None:
            results.append(res)
        if len(results) >= MAX_INLINE_RESULTS:
            break

    if not results:
        await iq.answer(
            [],
            cache_time=0,
            is_personal=True,
            switch_pm_text=to_sans_bold("Open Bot Menu"),
            switch_pm_parameter="start",
        )
        return

    try:
        await iq.answer(results, cache_time=0, is_personal=True)
    except RPCError as e:
        log.warning("Inline search answer failed: %s", getattr(e, "ID", e))
        await iq.answer(
            [],
            cache_time=0,
            is_personal=True,
            switch_pm_text=to_sans_bold("Open Bot Menu"),
            switch_pm_parameter="start",
        )
