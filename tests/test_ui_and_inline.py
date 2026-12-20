"""Focused unit tests for UI typography, colored buttons, inline share/repost, and live edits."""
import os
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pyrogram import enums, types
from pyrogram.parser.html import HTML

# Ensure config imports cleanly even in environments without a .env file.
os.environ.setdefault("API_ID", "123456")
os.environ.setdefault("API_HASH", "0123456789abcdef0123456789abcdef")
os.environ.setdefault("BOT_TOKEN", "123456:ABCDEF_dummy_token_for_tests")
os.environ.setdefault("OWNER_ID", "999999")

from bot.handlers import guard, inline, newpost, owner, register, resend, settings, start  # noqa: E402
from bot.handlers.router import CALLBACKS, STEPS  # noqa: E402
from bot.keyboards import btn, channel_grid, inline_btn, main_menu, nav  # noqa: E402
from bot.keyboards import posts as post_kb  # noqa: E402
from bot.services import errors, media, poster, screens  # noqa: E402
from bot.services.formatting import sc, sc_html, to_sans_bold, to_small_caps  # noqa: E402


def test_sans_bold_conversion():
    assert to_sans_bold("New Post 1/2") == "𝗡𝗲𝘄 𝗣𝗼𝘀𝘁 𝟭/𝟮"
    assert to_sans_bold("📂 My Posts") == "📂 𝗠𝘆 𝗣𝗼𝘀𝘁𝘀"
    # Already-styled Sans-Serif Bold stays unchanged
    assert to_sans_bold("𝗣𝗥𝗘𝗠𝗜𝗨𝗠") == "𝗣𝗥𝗘𝗠𝗜𝗨𝗠"
    assert to_sans_bold("𝗪𝗔𝗧𝗖𝗛 𝗡𝗢𝗪") == "𝗪𝗔𝗧𝗖𝗛 𝗡𝗢𝗪"


def test_small_caps_html_preserves_tags_urls_commands_mentions_and_code():
    raw = (
        "📢 <b>Select the channel</b>\n"
        "Use /newpost or <code>DD/MM/YYYY HH:MM</code> &lt;tag&gt;\n"
        "Link: https://t.me/InfinixPostRoBot?start=resendAb12 and @InfinixPostRoBot {username}"
    )
    rendered = sc_html(raw)
    assert "<b>ꜱᴇʟᴇᴄᴛ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ</b>" in rendered
    assert "/newpost" in rendered
    assert "<code>DD/MM/YYYY HH:MM</code>" in rendered
    assert "&lt;ᴛᴀɢ&gt;" in rendered
    assert "https://t.me/InfinixPostRoBot?start=resendAb12" in rendered
    assert "@InfinixPostRoBot" in rendered
    assert "{username}" in rendered
    # Slash in normal prose like Premium/Backup should still small-caps both sides
    assert sc("Premium/Backup") == "ᴘʀᴇᴍɪᴜᴍ/ʙᴀᴄᴋᴜᴘ"


def test_button_colors_and_sans_bold_fonts():
    mm = main_menu().inline_keyboard
    my_posts, new_post = mm[0]
    settings_btn = mm[1][0]

    assert my_posts.text == "📂 𝗠𝘆 𝗣𝗼𝘀𝘁𝘀"
    assert my_posts.style == enums.ButtonStyle.PRIMARY

    assert new_post.text == "✈️ 𝗡𝗲𝘄 𝗣𝗼𝘀𝘁"
    assert new_post.style == enums.ButtonStyle.SUCCESS

    assert settings_btn.text == "⚙️ 𝗦𝗲𝘁𝘁𝗶𝗻𝗴𝘀"
    assert settings_btn.style == enums.ButtonStyle.PRIMARY

    # Navigation uses Sans bold + blue
    menu_btn, back_btn = nav("mp:0")
    assert menu_btn.text == "🏠 𝗠𝗲𝗻𝘂" and menu_btn.style == enums.ButtonStyle.PRIMARY
    assert back_btn.text == "🔙 𝗕𝗮𝗰𝗸" and back_btn.style == enums.ButtonStyle.PRIMARY

    # Channel grid inert buttons use DEFAULT
    chs = [{"tg_chat_id": -1001 - i, "title": f"Channel {i}"} for i in range(15)]
    grid = channel_grid(chs, 0, "ml", "mp", "menu").inline_keyboard
    pager_row = grid[-2]
    assert pager_row[0].style == enums.ButtonStyle.DEFAULT
    assert pager_row[1].style == enums.ButtonStyle.DEFAULT
    assert pager_row[2].style == enums.ButtonStyle.PRIMARY


def test_post_keyboards_colors_and_inline_buttons():
    channel = {
        "tg_chat_id": -100123,
        "title": "Test Channel",
        "premium_url": "https://t.me/prem",
        "backup_url": "https://t.me/bak",
    }
    scheduled_post = {
        "token": "Ab12CdEf",
        "channel_id": -100123,
        "media_type": "photo",
        "file_id": "AgACAgIAAxkBAA",
        "status": "scheduled",
        "download_url": "https://t.me/watch",
    }
    sent_post = {**scheduled_post, "status": "sent", "message_id": 42}

    # Link rows: Premium/Backup blue, Watch Now red
    lr = post_kb.link_rows(channel, "https://t.me/watch")
    assert lr[0][0].style == enums.ButtonStyle.PRIMARY and lr[0][0].text == "𝗣𝗥𝗘𝗠𝗜𝗨𝗠"
    assert lr[0][1].style == enums.ButtonStyle.PRIMARY and lr[0][1].text == "𝗕𝗔𝗖𝗞-𝗨𝗣"
    assert lr[1][0].style == enums.ButtonStyle.DANGER and lr[1][0].text == "𝗪𝗔𝗧𝗖𝗛 𝗡𝗢𝗪"

    # Actions keyboard uses inline button for Share / Repost and green for New post in channel
    act_rows = post_kb.actions(sent_post, "InfinixPostRoBot").inline_keyboard
    share_btn = act_rows[0][0]
    assert share_btn.switch_inline_query_chosen_chat is not None
    assert share_btn.switch_inline_query_chosen_chat.query == "Ab12CdEf"
    assert share_btn.switch_inline_query_chosen_chat.allow_channel_chats is True
    assert share_btn.switch_inline_query_chosen_chat.allow_group_chats is True
    assert share_btn.switch_inline_query_chosen_chat.allow_user_chats is True
    assert share_btn.style == enums.ButtonStyle.PRIMARY
    assert share_btn.text == "📤 𝗦𝗵𝗮𝗿𝗲 / 𝗥𝗲𝗽𝗼𝘀𝘁"

    new_in_ch_btn = act_rows[3][0]
    assert new_in_ch_btn.style == enums.ButtonStyle.SUCCESS

    # Edit panel for scheduled post: red Schedule deletion, green Send Now, blue Share/Repost inline
    sched_rows = post_kb.edit_panel(scheduled_post, channel).inline_keyboard
    flat_sched = [b for r in sched_rows for b in r]
    by_cb = {b.callback_data: b for b in flat_sched if b.callback_data}
    assert by_cb[f"sd:{scheduled_post['token']}"].style == enums.ButtonStyle.DANGER
    assert by_cb[f"sn:{scheduled_post['token']}"].style == enums.ButtonStyle.SUCCESS
    inline_btns = [b for b in flat_sched if b.switch_inline_query_chosen_chat]
    assert len(inline_btns) == 1
    assert inline_btns[0].switch_inline_query_chosen_chat.query == "Ab12CdEf"

    # Edit panel for sent post: no Send Now button
    sent_rows = post_kb.edit_panel(sent_post, channel).inline_keyboard
    flat_sent = [b for r in sent_rows for b in r]
    assert all(b.callback_data != f"sn:{sent_post['token']}" for b in flat_sent)


@pytest.mark.asyncio
async def test_kurigram_mtproto_button_serialization():
    b_post = btn("✅ Send Now", "nsn", "tok", style=enums.ButtonStyle.SUCCESS)
    b_del = btn("🗑 Delete", "dl", "tok", style=enums.ButtonStyle.DANGER)
    b_norm = btn("✏️ Edit", "ed", "tok")
    b_inl = inline_btn("📤 Share / Repost", query="tok")

    raw_post = await b_post.write(None)
    raw_del = await b_del.write(None)
    raw_norm = await b_norm.write(None)
    raw_inl = await b_inl.write(None)

    assert raw_post.style.bg_success is True
    assert raw_del.style.bg_danger is True
    assert raw_norm.style.bg_primary is True
    assert raw_inl.style.bg_primary is True
    assert raw_inl.type.query == "tok"


def test_inline_build_result_all_media_types():
    channel = {
        "tg_chat_id": -100123,
        "title": "Test Channel",
        "signature": "<b>Join</b>",
        "premium_url": "https://t.me/p",
        "backup_url": "https://t.me/b",
    }
    expected_classes = {
        "photo": types.InlineQueryResultCachedPhoto,
        "video": types.InlineQueryResultCachedVideo,
        "animation": types.InlineQueryResultCachedAnimation,
        "document": types.InlineQueryResultCachedDocument,
        "audio": types.InlineQueryResultCachedAudio,
        "voice": types.InlineQueryResultCachedVoice,
    }
    for mtype, cls in expected_classes.items():
        post = {
            "token": f"tok_{mtype}",
            "channel_id": -100123,
            "media_type": mtype,
            "file_id": f"file_{mtype}",
            "caption_html": "Hello <b>World</b>",
            "download_url": "https://t.me/w",
            "status": "sent",
        }
        res = inline.build_result(post, channel)
        assert isinstance(res, cls)
        assert res.caption == "Hello <b>World</b>\n\n<b>Join</b>"
        assert res.reply_markup is not None
        assert res.parse_mode == enums.ParseMode.HTML


@pytest.mark.asyncio
async def test_inline_query_authorization_and_lookup(monkeypatch):
    # Unauthorized user gets empty results
    monkeypatch.setattr(inline, "is_authorized", AsyncMock(return_value=False))
    iq = SimpleNamespace(from_user=SimpleNamespace(id=111), query="Ab12", answer=AsyncMock())
    await inline.on_inline_query(MagicMock(), iq)
    iq.answer.assert_awaited_once_with([], cache_time=0, is_personal=True)

    # Authorized user with exact token returns matching post
    monkeypatch.setattr(inline, "is_authorized", AsyncMock(return_value=True))
    post_doc = {
        "token": "Ab12CdEf",
        "channel_id": -100123,
        "media_type": "photo",
        "file_id": "file_123",
        "caption_html": "Caption",
        "download_url": "https://t.me/d",
        "status": "sent",
    }
    ch_doc = {"tg_chat_id": -100123, "title": "Chan", "signature": "Sig"}
    monkeypatch.setattr(inline.posts, "get", AsyncMock(return_value=post_doc))
    monkeypatch.setattr(inline.channels, "get", AsyncMock(return_value=ch_doc))

    iq2 = SimpleNamespace(from_user=SimpleNamespace(id=999999), query="Ab12CdEf", answer=AsyncMock())
    await inline.on_inline_query(MagicMock(), iq2)
    args, kwargs = iq2.answer.await_args
    assert len(args[0]) == 1
    assert isinstance(args[0][0], types.InlineQueryResultCachedPhoto)
    assert args[0][0].id == "Ab12CdEf"
    assert kwargs["cache_time"] == 0
    assert kwargs["is_personal"] is True


@pytest.mark.asyncio
async def test_live_buttons_passes_reply_markup_kwarg(monkeypatch):
    client = MagicMock()
    client.edit_message_reply_markup = AsyncMock(return_value=None)
    post = {"token": "tok1", "message_id": 55, "download_url": "https://t.me/w"}
    channel = {"tg_chat_id": -100123, "premium_url": "https://t.me/p", "backup_url": None}

    err = await poster.live_buttons(client, post, channel)
    assert err is None
    client.edit_message_reply_markup.assert_awaited_once()
    call_args, call_kwargs = client.edit_message_reply_markup.await_args
    assert call_args == (-100123, 55)
    assert isinstance(call_kwargs["reply_markup"], types.InlineKeyboardMarkup)


def test_screens_small_caps_and_links():
    now = datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc)
    post = {
        "token": "Ab12CdEf",
        "channel_id": -100123,
        "status": "scheduled",
        "send_at": now,
    }
    ch = {"tg_chat_id": -100123, "title": "𝖩𝖺𝗏 𝖨𝗇𝖿𝗂𝗇𝗂𝗑"}
    text = screens.post_sent(post, ch, "InfinixPostRoBot")
    assert "𝖩𝖺𝗏 𝖨𝗇𝖿𝗂𝗇𝗂𝗑" in text
    assert "t.me/InfinixPostRoBot?start=resendAb12CdEf" in text
    assert to_small_caps("Post scheduled") in text

    panel_text = screens.edit_panel(post, ch, "InfinixPostRoBot")
    assert "t.me/InfinixPostRoBot?start=resendAb12CdEf" in panel_text
    assert to_small_caps("Select what you want to edit") in panel_text


def test_handlers_registered():
    app = MagicMock()
    register(app)
    assert "sn" in CALLBACKS
    assert "rs" in CALLBACKS
    assert "ed" in CALLBACKS
    assert "ed_media" in STEPS
    # Ensure guard + inline handlers added (Message, Callback, Inline in group -1 + owners + admins + router + inline)
    assert app.add_handler.call_count >= 15
    assert guard.DENIED.startswith("⛔ ")
    assert "ɴᴏᴛ ᴀᴜᴛʜᴏʀɪᴢᴇᴅ" in guard.DENIED
    assert "ᴛᴇʟᴇɢʀᴀᴍ" in errors.friendly(RuntimeError("x")) or "ꜱᴏᴍᴇᴛʜɪɴɢ" in errors.friendly(RuntimeError("x"))


@pytest.mark.asyncio
async def test_all_ui_html_templates_parse_cleanly():
    parser = HTML(None)
    ch = {"tg_chat_id": -100123, "title": "𝖩𝖺𝗏 & 𝖨𝗇𝖿𝗂𝗇𝗂𝗑", "signature": "<b>Sig</b>", "protect_content": False}
    post = {
        "token": "Ab12CdEf",
        "channel_id": -100123,
        "status": "scheduled",
        "send_at": datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc),
    }
    samples = [
        screens.WELCOME.format(username="@testuser"),
        screens.date_prompt("to send the post", "20/12/2026 15:00"),
        screens.post_sent(post, ch, "TestBot"),
        screens.edit_panel(post, ch, "TestBot"),
        start.HELP + start.OWNER_HELP,
        owner.ADD_CHANNEL_PROMPT,
        newpost.NO_CHANNELS,
        newpost.PICK_TEXT,
        newpost.MEDIA_TEXT.format(title="Test"),
        newpost.CAPTION_TEXT,
        newpost.LINK_TEXT,
        newpost.BAD_LINK,
        media.ALBUM_TEXT,
        media.STICKER_TEXT,
        media.ROUND_TEXT,
        media.NEED_MEDIA_TEXT,
        media.OTHER_TEXT,
        resend.PICK["r"],
        resend.PICK["i"],
        settings.PICK_TEXT,
        settings._option_screen(ch, "fwd")[0],
        settings._option_screen(ch, "sig")[0],
        settings._option_screen(ch, "bak")[0],
    ]
    for sample in samples:
        parsed = await parser.parse(sample)
        assert parsed["message"]
