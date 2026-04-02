import os
import sys
import time
import subprocess
import logging
import threading
from pyrogram import Client, filters, types

from config import OWNER
from database.model import (
    add_paid_quota,
    get_all_users,
    get_paid_users,
    get_user_stats,
    get_download_stats,
    reset_user_quota,
    block_user,
    unblock_user,
)
from utils import format_system_stats, get_system_stats, timeof_fmt
from engine.helper import sizeof_fmt


# State management for admin actions
_admin_state: dict[int, dict] = {}


def is_owner(user_id: int) -> bool:
    """Check if user is an owner"""
    return user_id in OWNER


def admin_panel_command(client: Client, message: types.Message):
    """Main admin panel command - /adminpanel"""
    user_id = message.from_user.id
    
    if not is_owner(user_id):
        message.reply_text("❌ لا تملك صلاحية استخدام هذا الأمر.", quote=True)
        return
    
    # Build admin panel keyboard
    markup = types.InlineKeyboardMarkup([
        [types.InlineKeyboardButton("🏓 فحص الاتصال", callback_data="admin:ping")],
        [types.InlineKeyboardButton("📈 إحصائيات الخادم", callback_data="admin:server_stats")],
        [types.InlineKeyboardButton("📊 إحصائيات التنزيل", callback_data="admin:download_stats")],
        [types.InlineKeyboardButton("👥 قائمة المستخدمين", callback_data="admin:users:0")],
        [types.InlineKeyboardButton("💳 المستخدمون المدفوعون", callback_data="admin:paid_users:0")],
        [types.InlineKeyboardButton("➕ إضافة رصيد", callback_data="admin:add_credits")],
        [types.InlineKeyboardButton("🔄 إعادة تعيين الحصة", callback_data="admin:reset_quota")],
        [types.InlineKeyboardButton("🚫 حظر مستخدم", callback_data="admin:block_user")],
        [types.InlineKeyboardButton("⬆️ تحديث yt-dlp وإعادة التشغيل", callback_data="admin:update_ytdlp")],
    ])
    
    message.reply_text(
        "📊 **لوحة الإدارة**\n\nاختر إجراءً:",
        reply_markup=markup,
        quote=True
    )


def admin_callback_handler(client: Client, callback_query: types.CallbackQuery):
    """Handle all admin panel callbacks"""
    user_id = callback_query.from_user.id
    
    if not is_owner(user_id):
        callback_query.answer("❌ لا تملك صلاحية", show_alert=True)
        return
    
    data = callback_query.data
    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    
    if action == "ping":
        handle_ping(client, callback_query)
    elif action == "server_stats":
        handle_server_stats(client, callback_query)
    elif action == "download_stats":
        handle_download_stats(client, callback_query)
    elif action == "users":
        page = int(parts[2]) if len(parts) > 2 else 0
        handle_users_list(client, callback_query, page)
    elif action == "paid_users":
        page = int(parts[2]) if len(parts) > 2 else 0
        handle_paid_users_list(client, callback_query, page)
    elif action == "add_credits":
        handle_add_credits_prompt(client, callback_query)
    elif action == "reset_quota":
        handle_reset_quota_prompt(client, callback_query)
    elif action == "block_user":
        handle_block_user_prompt(client, callback_query)
    elif action == "user_action":
        target_user = int(parts[2]) if len(parts) > 2 else 0
        sub_action = parts[3] if len(parts) > 3 else ""
        handle_user_action(client, callback_query, target_user, sub_action)
    elif action == "update_ytdlp":
        handle_update_ytdlp(client, callback_query)
    elif action == "update_ytdlp_confirm":
        handle_update_ytdlp_confirm(client, callback_query)
    elif action == "back":
        handle_back_to_menu(client, callback_query)


def handle_ping(client: Client, callback_query: types.CallbackQuery):
    """Handle ping action"""
    start_time = time.time()
    callback_query.answer()
    end_time = time.time()
    ping_ms = (end_time - start_time) * 1000
    
    callback_query.message.edit_text(
        f"🏓 **تم الرد**\n\nزمن الاستجابة: `{ping_ms:.2f}` مللي ثانية",
        reply_markup=types.InlineKeyboardMarkup([
            [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
        ])
    )


def handle_server_stats(client: Client, callback_query: types.CallbackQuery):
    """Handle server stats - same as /stats but inline"""
    try:
        owner_stats, _ = format_system_stats()
        text = owner_stats.replace("⌬─────「 الإحصائيات 」─────⌬\n\n", "📈 **إحصائيات الخادم**\n\n")
    except Exception as e:
        text = f"❌ خطأ أثناء جلب الإحصائيات: {e}"
    
    try:
        callback_query.message.edit_text(
            text,
            reply_markup=types.InlineKeyboardMarkup([
                [types.InlineKeyboardButton("🔄 تحديث", callback_data="admin:server_stats")],
                [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
            ])
        )
    except Exception:
        callback_query.answer("لا توجد تغييرات", show_alert=False)


def handle_download_stats(client: Client, callback_query: types.CallbackQuery):
    """Handle download statistics"""
    callback_query.answer("جارٍ التحميل...")
    
    stats = get_download_stats()
    
    text = f"""📊 **إحصائيات التنزيل**

👥 **إجمالي المستخدمين:** {stats['total_users']}
💳 **المستخدمون المدفوعون:** {stats['paid_users']}
📥 **إجمالي التنزيلات (المتبقي المجاني):** {stats['total_free_remaining']}
💰 **إجمالي الأرصدة المدفوعة:** {stats['total_paid']}
📊 **حجم اليوم:** {stats['total_bandwidth_used'] / (1024**3):.2f} GB
📈 **الحجم الكلي:** {stats['all_time_bandwidth'] / (1024**3):.2f} GB
"""
    
    try:
        callback_query.message.edit_text(
            text,
            reply_markup=types.InlineKeyboardMarkup([
                [types.InlineKeyboardButton("🔄 تحديث", callback_data="admin:download_stats")],
                [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
            ])
        )
    except Exception:
        callback_query.answer("لا توجد تغييرات", show_alert=False)


def handle_users_list(client: Client, callback_query: types.CallbackQuery, page: int):
    """Handle users list with pagination"""
    callback_query.answer()
    
    users, total = get_all_users(page=page, per_page=10)
    total_pages = (total + 9) // 10
    
    if not users:
        text = "‏👥 **قائمة المستخدمين**\n\nلا يوجد مستخدمون."
    else:
        text = f"👥 **قائمة المستخدمين** (الصفحة {page + 1}/{total_pages})\n"
        text += "━━━━━━━━━━━━━━━━━━\n\n"
        for user in users:
            status = "🚫" if user.get('is_blocked') else "✅"
            paid_badge = " 💳" if user.get('paid', 0) > 0 else ""
            # Build name display
            name = user.get('first_name') or ""
            if user.get('username'):
                name = f"{name} @{user['username']}".strip()
            name_line = f"\n   ‏👤 {name}" if name else ""
            text += f"{status} `{user['user_id']}`{paid_badge}{name_line}\n"
            text += f"   🆓 مجاني: {user['free']} | 💰 مدفوع: {user['paid']}\n"
            text += "──────────────────\n"
    
    # Navigation buttons
    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ السابق", callback_data=f"admin:users:{page-1}"))
    if page < total_pages - 1:
        nav_buttons.append(types.InlineKeyboardButton("➡️ التالي", callback_data=f"admin:users:{page+1}"))
    
    keyboard = []
    if nav_buttons:
        keyboard.append(nav_buttons)
    keyboard.append([types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")])
    
    try:
        callback_query.message.edit_text(text, reply_markup=types.InlineKeyboardMarkup(keyboard))
    except Exception:
        callback_query.answer("لا توجد تغييرات", show_alert=False)


def handle_paid_users_list(client: Client, callback_query: types.CallbackQuery, page: int):
    """Handle paid users list with pagination"""
    callback_query.answer()
    
    users, total = get_paid_users(page=page, per_page=10)
    total_pages = max(1, (total + 9) // 10)
    
    if not users:
        text = "💳 **المستخدمون المدفوعون**\n\nلا يوجد مستخدمون مدفوعون."
    else:
        text = f"💳 **المستخدمون المدفوعون** (الصفحة {page + 1}/{total_pages})\n"
        text += "━━━━━━━━━━━━━━━━━━\n\n"
        for user in users:
            name = user.get('first_name') or ""
            if user.get('username'):
                name = f"{name} @{user['username']}".strip()
            name_line = f"\n   ‏👤 {name}" if name else ""
            text += f"💰 `{user['user_id']}`{name_line}\n"
            text += f"   💵 {user['paid']} رصيد\n"
            text += "──────────────────\n"
    
    # Navigation buttons
    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ السابق", callback_data=f"admin:paid_users:{page-1}"))
    if page < total_pages - 1:
        nav_buttons.append(types.InlineKeyboardButton("➡️ التالي", callback_data=f"admin:paid_users:{page+1}"))
    
    keyboard = []
    if nav_buttons:
        keyboard.append(nav_buttons)
    keyboard.append([types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")])
    
    callback_query.message.edit_text(text, reply_markup=types.InlineKeyboardMarkup(keyboard))


def handle_add_credits_prompt(client: Client, callback_query: types.CallbackQuery):
    """Prompt for adding credits"""
    callback_query.answer()
    user_id = callback_query.from_user.id
    
    _admin_state[user_id] = {"action": "add_credits"}
    
    callback_query.message.edit_text(
        "➕ **إضافة رصيد**\n\nأرسل رسالة بهذا التنسيق:\n`USER_ID الكمية`\n\nمثال: `123456789 50`",
        reply_markup=types.InlineKeyboardMarkup([
            [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
        ])
    )


def handle_reset_quota_prompt(client: Client, callback_query: types.CallbackQuery):
    """Prompt for resetting quota"""
    callback_query.answer()
    user_id = callback_query.from_user.id
    
    _admin_state[user_id] = {"action": "reset_quota"}
    
    callback_query.message.edit_text(
        "🔄 **إعادة تعيين الحصة**\n\nأرسل User ID الخاص بالمستخدم لإعادة التعيين:",
        reply_markup=types.InlineKeyboardMarkup([
            [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
        ])
    )


def handle_block_user_prompt(client: Client, callback_query: types.CallbackQuery):
    """Prompt for blocking user"""
    callback_query.answer()
    user_id = callback_query.from_user.id
    
    _admin_state[user_id] = {"action": "block_user"}
    
    callback_query.message.edit_text(
        "🚫 **حظر مستخدم**\n\nأرسل User ID الخاص بالمستخدم لحظره:",
        reply_markup=types.InlineKeyboardMarkup([
            [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
        ])
    )


def handle_user_action(client: Client, callback_query: types.CallbackQuery, target_user: int, action: str):
    """Handle specific user actions"""
    callback_query.answer()
    
    if action == "add":
        add_paid_quota(target_user, 10)
        callback_query.answer("✅ تمت إضافة 10 رصيد", show_alert=True)
    elif action == "reset":
        reset_user_quota(target_user)
        callback_query.answer("✅ تمت إعادة تعيين الحصة", show_alert=True)
    elif action == "block":
        block_user(target_user)
        callback_query.answer("✅ تم حظر المستخدم", show_alert=True)
    elif action == "unblock":
        unblock_user(target_user)
        callback_query.answer("✅ تم فك حظر المستخدم", show_alert=True)


def handle_back_to_menu(client: Client, callback_query: types.CallbackQuery):
    """Return to main admin menu"""
    user_id = callback_query.from_user.id
    
    # Clear any pending state
    _admin_state.pop(user_id, None)
    
    try:
        callback_query.answer()
    except Exception:
        pass  # Ignore if callback expired
    
    markup = types.InlineKeyboardMarkup([
        [types.InlineKeyboardButton("🏓 فحص الاتصال", callback_data="admin:ping")],
        [types.InlineKeyboardButton("📈 إحصائيات الخادم", callback_data="admin:server_stats")],
        [types.InlineKeyboardButton("📊 إحصائيات التنزيل", callback_data="admin:download_stats")],
        [types.InlineKeyboardButton("👥 قائمة المستخدمين", callback_data="admin:users:0")],
        [types.InlineKeyboardButton("💳 المستخدمون المدفوعون", callback_data="admin:paid_users:0")],
        [types.InlineKeyboardButton("➕ إضافة رصيد", callback_data="admin:add_credits")],
        [types.InlineKeyboardButton("🔄 إعادة تعيين الحصة", callback_data="admin:reset_quota")],
        [types.InlineKeyboardButton("🚫 حظر مستخدم", callback_data="admin:block_user")],
        [types.InlineKeyboardButton("⬆️ تحديث yt-dlp وإعادة التشغيل", callback_data="admin:update_ytdlp")],
    ])
    
    callback_query.message.edit_text(
        "📊 **لوحة الإدارة**\n\nاختر إجراءً:",
        reply_markup=markup
    )


def admin_text_handler(client: Client, message: types.Message):
    """Handle text input for admin actions"""
    user_id = message.from_user.id
    
    if not is_owner(user_id):
        return
    
    if user_id not in _admin_state:
        return
    
    text = message.text.strip()
    
    # If it's a command (starts with /), clear state and let other handlers process it
    if text.startswith("/"):
        _admin_state.pop(user_id, None)
        return
    
    state = _admin_state[user_id]
    action = state.get("action")
    
    if action == "add_credits":
        try:
            parts = text.split()
            target_id = int(parts[0])
            amount = int(parts[1])
            add_paid_quota(target_id, amount)
            message.reply_text(f"✅ تمت إضافة {amount} رصيد للمستخدم {target_id}", quote=True)
        except (ValueError, IndexError):
            message.reply_text("❌ تنسيق غير صحيح. استخدم: `USER_ID الكمية`", quote=True)
        finally:
            _admin_state.pop(user_id, None)
    
    elif action == "reset_quota":
        try:
            target_id = int(text)
            reset_user_quota(target_id)
            message.reply_text(f"✅ تمت إعادة تعيين الحصة للمستخدم {target_id}", quote=True)
        except ValueError:
            message.reply_text("❌ User ID غير صالح", quote=True)
        finally:
            _admin_state.pop(user_id, None)
    
    elif action == "block_user":
        try:
            target_id = int(text)
            block_user(target_id)
            message.reply_text(f"✅ المستخدم {target_id} تم حظره", quote=True)
        except ValueError:
            message.reply_text("❌ User ID غير صالح", quote=True)
        finally:
            _admin_state.pop(user_id, None)


def handle_update_ytdlp(client: Client, callback_query: types.CallbackQuery):
    """Show update confirmation with current version info."""
    callback_query.answer()
    
    from engine.generic import get_ytdlp_version
    current_version = get_ytdlp_version()
    
    callback_query.message.edit_text(
        f"⬆️ **تحديث yt-dlp وإعادة التشغيل**\n\n"
        f"📦 الإصدار الحالي: `{current_version}`\n\n"
        f"⚠️ **تنبيه:** سيتوقف البوت للحظة ثم سيعمل مجددًا.\n"
        f"سيتم إيقاف التنزيلات النشطة.\n\n"
        f"هل تريد المتابعة؟",
        reply_markup=types.InlineKeyboardMarkup([
            [types.InlineKeyboardButton("✅ نعم، حدّث وأعد التشغيل", callback_data="admin:update_ytdlp_confirm")],
            [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
        ])
    )


def handle_update_ytdlp_confirm(client: Client, callback_query: types.CallbackQuery):
    """Actually update yt-dlp and restart the bot."""
    callback_query.answer("جارٍ التحديث...")
    
    from engine.generic import get_ytdlp_version, save_update_info, run_ytdlp_pip_upgrade
    old_version = get_ytdlp_version()
    
    # Show progress
    callback_query.message.edit_text(
        f"⏳ **جارٍ التحديث yt-dlp...**\n\n"
        f"📦 الإصدار الحالي: `{old_version}`\n"
        f"⏳ جارٍ تنزيل التحديث وتثبيته..."
    )
    
    try:
        is_success, output = run_ytdlp_pip_upgrade()
        
        if is_success:
            # Extract new version
            import re
            version_match = re.search(r"yt-dlp-(\S+)", output)
            new_version = version_match.group(1) if version_match else "unknown"
            
            save_update_info(old_version, new_version)
            
            callback_query.message.edit_text(
                f"✅ **yt-dlp تم تحديثه بنجاح!**\n\n"
                f"📦 `{old_version}` → `{new_version}`\n\n"
                f"🔄 يتم الآن إعادة تشغيل البوت..."
            )
        else:
            callback_query.message.edit_text(
                f"✅ **yt-dlp محدث بالفعل** (`{old_version}`)\n\n"
                f"🔄 ستتم إعادة التشغيل على أي حال..."
            )
        
        logging.info("🔄 Bot restart requested from admin panel")
        
        # Restart the bot process after a short delay
        def restart_bot():
            time.sleep(2)  # Give time for the message to be sent
            logging.info("Restarting bot process...")
            # Use subprocess.Popen instead of os.execv to handle Windows paths with spaces
            subprocess.Popen([sys.executable] + sys.argv)
            os._exit(0)
        
        threading.Thread(target=restart_bot, daemon=True).start()
        
    except subprocess.TimeoutExpired:
        callback_query.message.edit_text(
            "❌ **فشل التحديث** — timeout\n\nاستغرق التحديث وقتًا طويلًا جدًا.",
            reply_markup=types.InlineKeyboardMarkup([
                [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
            ])
        )
    except Exception as e:
        logging.error("Failed to update yt-dlp from admin panel: %s", e)
        callback_query.message.edit_text(
            f"❌ **فشل التحديث**\n\nخطأ: `{e}`",
            reply_markup=types.InlineKeyboardMarkup([
                [types.InlineKeyboardButton("🔙 رجوع", callback_data="admin:back")]
            ])
        )

