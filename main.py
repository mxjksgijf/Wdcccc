import os
import time
import random
import re
from database import Database
from audio_engine import google_search_music, download_audio

db = Database()

class PlayerState:
    def __init__(self):
        self.queue = []
        self.history = []
        self.current = None
        self.paused = False
        self.repeat = "off"  # off | track | list
        self.shuffle = False
        self.volume = 100
        self.speed = 1.0
        self.bass = 0
        self.treble = 0
        self.position = 0
        self.last_search = {}  # {user_guid: [results]}
        self.game = {"active": False, "rounds": 0, "answer": None, "hint": None}

player = PlayerState()

HELP_TEXT = """🎵 پخش و جست‌وجو
━━━━━━━━
┊سرچ + نام آهنگ
┊سرچ موزیک + عبارت
┊خواننده + نام خواننده
┊پخش + نام آهنگ
┊پخش (ریپلای روی فایل)
┊موزیک رندوم
┊دانلود آهنگ
┊ارسال شماره نتیجه

⏯ کنترل آهنگ
━━━━━━━━
┊مکث | ادامه | توقف
┊بعدی | قبلی | از اول
┊جلو / عقب + ثانیه
┊پرش + زمان
┊صف پخش | تاریخچه پخش
┊حذف از صف + شماره
┊پاک کردن صف
┊پخش تصادفی
┊تکرار آهنگ | تکرار لیست
┊لغو تکرار | اتمام
┊عنوان + متن

🔊 تنظیمات صدا
━━━━━━━━
┊ولوم + عدد (۱ تا ۲۰۰)
┊سرعت + عدد (۱ تا ۵)
┊بیس / تریبل + عدد (۰ تا ۱۰۰)
┊ریست صدا

📁 لیست شخصی
━━━━━━━━
┊لیست ۱ تا ۳ (ریپلای روی آهنگ)
┊نمایش لیست
┊پخش لیست + شماره
┊پاک لیست + شماره

🎤 ویس‌چت
━━━━━━━━
┊کال | جوین | خروج
┊قطع کال | لغو کال
┊میوت همه | آنمیوت همه
┊میوت / آنمیوت + کاربر

🏆 مسابقه حدس آهنگ
━━━━━━━━
┊شروع مسابقه + تعداد
┊راهنمایی | امتیاز مسابقه
┊پایان مسابقه

ℹ️ اطلاعات
━━━━━━━━
┊وضعیت | اشتراک | پینگ
┊مقام من | سازنده | راهنما"""

def fa_to_en_digits(text):
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))

async def handle_command(reply, text, user_guid, replied_msg=None, chat_guid=None):
    t = fa_to_en_digits(text.strip())
    start_time = time.time()

    if not db.data["active"] and not (db.is_owner(user_guid) and t in ["فعال", "تغییر وضعیت"]):
        return

    # ---------- اطلاعات ----------
    if t == "راهنما":
        await reply(HELP_TEXT)
    elif t == "پینگ":
        ms = int((time.time() - start_time) * 1000)
        await reply(f"🏓 پینگ: {ms} میلی‌ثانیه")
    elif t == "وضعیت":
        status = "روشن ✅" if db.data["active"] else "خاموش ❌"
        await reply(
            f"وضعیت ربات: {status}\n"
            f"آهنگ در حال پخش: {player.current['title'] if player.current else 'ندارد'}\n"
            f"تعداد در صف: {len(player.queue)}"
        )
    elif t == "مقام من":
        role = (
            "مالک 👑" if db.is_owner(user_guid)
            else "ادمین 🛡" if db.is_admin(user_guid)
            else "ویژه ⭐" if db.is_vip(user_guid)
            else "کاربر عادی"
        )
        await reply(f"مقام شما: {role}")
    elif t == "سازنده":
        await reply("ساخته‌شده برای مدیریت موزیک و ویس‌چت روبیکا.")
    elif t == "اشتراک":
        await reply("وضعیت اشتراک: فعال")

    # ---------- پخش و جست‌وجو ----------
    elif t.startswith("سرچ موزیک ") or t.startswith("سرچ ") or t.startswith("خواننده "):
        query = re.sub(r"^(سرچ موزیک|سرچ|خواننده)\s+", "", t)
        results = google_search_music(query)
        if not results:
            return await reply("❌ نتیجه‌ای پیدا نشد.")
        player.last_search[user_guid] = results
        msg = "\n".join([f"{r['id']}. {r['title']}\n{r['url']}" for r in results])
        await reply(f"🔎 نتایج جست‌وجو:\n{msg}\n\nبرای پخش، شماره نتیجه را بفرستید.")

    elif t.isdigit() and user_guid in player.last_search:
        idx = int(t) - 1
        results = player.last_search[user_guid]
        if 0 <= idx < len(results):
            item = results[idx]
            player.queue.append(item)
            await reply(f"✅ به صف اضافه شد:\n{item['title']}")

    elif t.startswith("پخش "):
        query = t.replace("پخش ", "", 1).strip()
        await reply(f"⏳ در حال جست‌وجو و دانلود: {query}")
        try:
            track = download_audio(query)
            player.queue.append(track)
            if not player.current:
                player.current = player.queue.pop(0)
            await reply(f"▶️ در حال پخش: {player.current['title']}")
        except Exception as e:
            await reply(f"❌ خطا در دانلود: {e}")

    elif t == "موزیک رندوم":
        sample_queries = ["آهنگ شاد ایرانی", "موزیک جدید پاپ", "آهنگ بی‌کلام"]
        q = random.choice(sample_queries)
        await reply(f"🎲 انتخاب تصادفی: {q}")

    # ---------- کنترل آهنگ ----------
    elif t == "مکث":
        player.paused = True
        await reply("⏸ پخش متوقف شد (مکث).")
    elif t == "ادامه":
        player.paused = False
        await reply("▶️ پخش ادامه یافت.")
    elif t in ["توقف", "اتمام"]:
        player.current = None
        player.paused = False
        await reply("⏹ پخش متوقف شد.")
    elif t == "بعدی":
        if player.queue:
            if player.current:
                player.history.append(player.current)
            player.current = player.queue.pop(0)
            await reply(f"⏭ آهنگ بعدی: {player.current['title']}")
        else:
            await reply("صف پخش خالی است.")
    elif t == "قبلی":
        if player.history:
            player.current = player.history.pop()
            await reply(f"⏮ برگشت به: {player.current['title']}")
        else:
            await reply("تاریخچه خالی است.")
    elif t == "از اول":
        player.position = 0
        await reply("🔄 آهنگ از ابتدا پخش می‌شود.")
    elif t.startswith("جلو "):
        nums = re.findall(r"\d+", t)
        sec = int(nums[0]) if nums else 10
        player.position += sec
        await reply(f"⏩ {sec} ثانیه جلو رفت.")
    elif t.startswith("عقب "):
        nums = re.findall(r"\d+", t)
        sec = int(nums[0]) if nums else 10
        player.position = max(0, player.position - sec)
        await reply(f"⏪ {sec} ثانیه عقب رفت.")
    elif t == "صف پخش":
        if not player.queue:
            return await reply("صف پخش خالی است.")
        msg = "\n".join([f"{i+1}. {x['title']}" for i, x in enumerate(player.queue)])
        await reply(f"📜 صف پخش:\n{msg}")
    elif t == "تاریخچه پخش":
        if not player.history:
            return await reply("تاریخچه خالی است.")
        msg = "\n".join([f"{i+1}. {x['title']}" for i, x in enumerate(player.history[-10:])])
        await reply(f"🕒 تاریخچه:\n{msg}")
    elif t.startswith("حذف از صف "):
        nums = re.findall(r"\d+", t)
        if nums:
            num = int(nums[0]) - 1
            if 0 <= num < len(player.queue):
                removed = player.queue.pop(num)
                await reply(f"🗑 حذف شد: {removed['title']}")
    elif t == "پاک کردن صف":
        player.queue.clear()
        await reply("🧹 صف پخش پاک شد.")
    elif t == "پخش تصادفی":
        player.shuffle = not player.shuffle
        random.shuffle(player.queue)
        await reply(f"🔀 پخش تصادفی: {'روشن' if player.shuffle else 'خاموش'}")
    elif t == "تکرار آهنگ":
        player.repeat = "track"
        await reply("🔂 تکرار تک آهنگ فعال شد.")
    elif t == "تکرار لیست":
        player.repeat = "list"
        await reply("🔁 تکرار لیست فعال شد.")
    elif t == "لغو تکرار":
        player.repeat = "off"
        await reply("تکرار لغو شد.")

    # ---------- تنظیمات صدا ----------
    elif t.startswith("ولوم "):
        nums = re.findall(r"\d+", t)
        if nums:
            player.volume = max(1, min(200, int(nums[0])))
            await reply(f"🔊 ولوم روی {player.volume}% تنظیم شد.")
    elif t.startswith("سرعت "):
        nums = re.findall(r"\d+(?:\.\d+)?", t)
        if nums:
            player.speed = max(1.0, min(5.0, float(nums[0])))
            await reply(f"⏩ سرعت پخش روی {player.speed}x تنظیم شد.")
    elif t.startswith("بیس "):
        nums = re.findall(r"\d+", t)
        if nums:
            player.bass = max(0, min(100, int(nums[0])))
            await reply(f"🎚 بیس روی {player.bass} تنظیم شد.")
    elif t.startswith("تریبل "):
        nums = re.findall(r"\d+", t)
        if nums:
            player.treble = max(0, min(100, int(nums[0])))
            await reply(f"🎚 تریبل روی {player.treble} تنظیم شد.")
    elif t == "ریست صدا":
        player.volume, player.speed, player.bass, player.treble = 100, 1.0, 0, 0
        await reply("♻️ تنظیمات صدا به حالت پیش‌فرض بازگشت.")

    # ---------- لیست شخصی ----------
    elif t in ["لیست 1", "لیست 2", "لیست 3"] and replied_msg:
        slot = t.split()[1]
        user_pl = db.data["playlists"].setdefault(user_guid, {"1": [], "2": [], "3": []})
        user_pl[slot].append(str(replied_msg))
        db.save()
        await reply(f"📁 به لیست {slot} اضافه شد.")
    elif t == "نمایش لیست":
        user_pl = db.data["playlists"].get(user_guid, {"1": [], "2": [], "3": []})
        msg = "\n".join([f"لیست {k}: {len(v)} آهنگ" for k, v in user_pl.items()])
        await reply(f"📂 لیست‌های شما:\n{msg}")
    elif t.startswith("پاک لیست "):
        slot = t.split()[-1]
        if slot in ["1", "2", "3"]:
            db.data["playlists"].setdefault(user_guid, {"1": [], "2": [], "3": []})[slot] = []
            db.save()
            await reply(f"🗑 لیست {slot} پاک شد.")

    # ---------- مسابقه حدس آهنگ ----------
    elif t.startswith("شروع مسابقه"):
        nums = re.findall(r"\d+", t)
        rounds = int(nums[0]) if nums else 5
        player.game = {"active": True, "rounds": rounds, "answer": "نمونه", "hint": "شروع با حرف ن"}
        await reply(f"🏆 مسابقه حدس آهنگ با {rounds} راند شروع شد!\nاولین پاسخ صحیح: ۳ امتیاز")
    elif t == "راهنمایی" and player.game["active"]:
        await reply(f"💡 راهنمایی: {player.game['hint']}")
    elif t == "امتیاز مسابقه":
        scores = sorted(db.data["game_scores"].items(), key=lambda x: x[1], reverse=True)
        msg = "\n".join([f"{k}: {v} امتیاز" for k, v in scores[:10]]) or "هنوز امتیازی ثبت نشده."
        await reply(f"🏅 جدول امتیازات:\n{msg}")
    elif t == "پایان مسابقه":
        player.game["active"] = False
        await reply("🏁 مسابقه به پایان رسید.")
    elif player.game["active"] and player.game["answer"] and player.game["answer"] in t:
        db.data["game_scores"][user_guid] = db.data["game_scores"].get(user_guid, 0) + 3
        db.save()
        player.game["active"] = False
        await reply("🎉 درست گفتی! +۳ امتیاز")

    # ---------- ویس‌چت ----------
    elif t in ["کال", "جوین", "خروج", "قطع کال", "لغو کال", "میوت همه", "آنمیوت همه"]:
        await reply(f"🎤 دستور ویس‌چت «{t}» دریافت شد (برای اجرا باید متد کال کتابخانه را متصل کنید).")

    # ---------- دستورات مالک و ادمین ----------
    elif t == "تغییر وضعیت" and db.is_admin(user_guid):
        db.data["active"] = not db.data["active"]
        db.save()
        await reply(f"وضعیت ربات تغییر کرد: {'فعال' if db.data['active'] else 'غیرفعال'}")
    elif t == "تنظیم تارگت" and db.is_owner(user_guid):
        db.data["target_group"] = chat_guid
        db.save()
        await reply("🎯 این گروه به عنوان تارگت تنظیم شد.")
    elif t == "تارگت من" and db.is_owner(user_guid):
        await reply(f"تارگت فعلی: {db.data['target_group']}")
    elif t == "لیست ادمین" and db.is_admin(user_guid):
        await reply("🛡 ادمین‌ها:\n" + ("\n".join(db.data["admins"]) or "خالی"))
    elif t == "لیست ویژه" and db.is_owner(user_guid):
        await reply("⭐ ویژه:\n" + ("\n".join(db.data["vips"]) or "خالی"))
    elif t == "ویس روشن" and db.is_owner(user_guid):
        db.data["owner_voice"]["enabled"] = True
        db.save()
        await reply("ویس مالک روشن شد.")
    elif t == "ویس خاموش" and db.is_owner(user_guid):
        db.data["owner_voice"]["enabled"] = False
        db.save()
        await reply("ویس مالک خاموش شد.")

if __name__ == "__main__":
    from rubpy import Client

    session_name = os.getenv("SESSION_NAME", "music_bot")
    client = Client(name=session_name)

    @client.on_message_updates()
    async def on_message(update):
        if getattr(update, "raw_text", None):
            await handle_command(
                reply=update.reply,
                text=update.raw_text,
                user_guid=update.author_guid,
                replied_msg=getattr(update, "reply_message_id", None),
                chat_guid=getattr(update, "object_guid", None)
            )

    print("Bot is running...")
    client.run()
