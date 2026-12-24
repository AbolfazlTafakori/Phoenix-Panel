"""What the bot says, as the owner may put it in their own words. A text is plain: a first
line, an empty line, the rest. On a screen the first line is the title. {in braces} stands
what the shop fills in; a text of the owner's may leave any of it out, but not invent one."""
import html
import re

GROUPS = {"start": "👋 شروع و خرید", "mine": "📦 سرویس و کیف پول", "more": "🎁 جایزه و پشتیبانی",
          "order": "🧾 پیام‌های سفارش", "alert": "⏳ هشدار و تمدید", "camp": "📣 کمپین‌ها"}

# key: (group, what the owner knows it as, the text)
WORDS = {
    "new": ("start", "منوی مشتری تازه", "🔥 اینترنت آزاد، بدون دردسر\n\nسلام {name} 👋\nتا وصل شدن فقط سه قدم مانده است:"),
    "back": ("start", "منوی مشتری قدیمی", "🔥 {name} عزیز، خوش برگشتید"),
    "buy": ("start", "خرید سرویس", "🛒 فقط به یک سؤال جواب بدهید\n\nسرویس را برای چه کسی می‌خواهید؟"),
    "off": ("start", "وقتی فروش بسته است", "⏸ فروش موقتاً متوقف است\n\nبه‌زودی برمی‌گردیم."),
    "config": ("start", "دسته‌های کانفیگ", "⚡ کدام به کار شما می‌آید؟"),
    "panel": ("start", "دسته‌های نمایندگی", "🖥 چطور می‌خواهید بفروشید؟"),
    "bulk": ("start", "خرید انبوه", "🛒 خرید انبوه\n\nبرای خانواده، همکاران یا فروش؛ همه را یک‌جا بگیرید."),
    "custom": ("start", "پلن دلخواه", "⚙️ سرویس به اندازهٔ خودتان\n\nحجم و مدت را کم و زیاد کنید؛ قیمت همان لحظه حساب می‌شود."),
    "lock": ("start", "عضویت در کانال", "📣 عضویت در کانال\n\nخبرها و اطلاعیه‌ها را در کانال می‌گذاریم تا چیزی را از دست ندهید.\nعضو شوید و بعد «عضو شدم» را بزنید تا ربات برایتان باز شود."),
    "none": ("mine", "وقتی سرویسی ندارد", "📦 سرویس‌های من\n\nجای اولین سرویستان اینجا خالی است."),
    "renew": ("mine", "صفحهٔ تمدید", "🔄 تمدید سرویس\n\nهمین سرویس را ادامه دهید و وصل بمانید."),
    "extra": ("mine", "حجم و زمان اضافه", "➕ افزایش حجم و زمان\n\nکم آوردید؟ لازم نیست سرویس تازه بخرید؛ به همین یکی اضافه کنید."),
    "wallet": ("mine", "کیف پول", "💰 کیف پول\n\nیک بار شارژ کنید؛ خرید و تمدید بعدی فقط یک لمس است، بدون درگاه و رسید."),
    "lessons": ("mine", "آموزش‌ها", "📚 آموزش‌ها\n\nچند قدم ساده تا وصل شدن. دستگاهتان یا موضوع را انتخاب کنید."),
    "rotate": ("mine", "تعویض لینک", "🔑 تعویض لینک اتصال\n\nلینک دست کسی افتاده؟ لینک تازه بگیرید تا لینک قبلی همان لحظه از کار بیفتد."),
    "trial": ("more", "اکانت تست", "🎁 اول امتحان کنید، بعد بخرید\n\nبه حرف ما تکیه نکنید؛ روی اینترنت خودتان بسنجید."),
    "invite": ("more", "زیرمجموعه‌گیری", "👥 دوستانتان وصل می‌شوند، شما جایزه می‌گیرید"),
    "banner": ("more", "متن زیر بنر دعوت", "🔥 اینترنت آزاد، بدون دردسر\n\nمن از فونیکس وریفای استفاده می‌کنم؛ تو هم با این لینک عضو شو:\n{link}"),
    "wheel": ("more", "گردونهٔ شانس", "🎯 گردونهٔ شانس\n\nیک چرخش رایگان؛ شاید خرید بعدی‌تان مهمان ما باشید!"),
    "agent": ("more", "همکاری در فروش", "💼 ارزان‌تر بخرید، بیشتر سود کنید\n\nکانفیگ می‌فروشید؟ قیمت همکار بگیرید."),
    "support": ("more", "پشتیبانی", "💬 پشتیبانی\n\nتنها نمی‌مانید؛ بگویید مشکل از کجاست تا با هم حلش کنیم."),
    "wrote": ("more", "بعد از ارسال تیکت", "✅ پیام شما به پشتیبانی رسید\n\nخیالتان راحت؛ پیگیرش هستیم و جواب همین‌جا می‌آید."),
    "receipt": ("order", "رسید کارت رسید", "✅ رسید دریافت شد.\n\nبعد از بررسی، نتیجه را همین‌جا خبر می‌دهیم. از صبوری شما ممنونیم."),
    "bought": ("order", "خرید ثبت شد", "✅ خرید شما ثبت شد\n\nداریم سرویستان را آماده می‌کنیم؛ به محض تحویل، همین‌جا خبرتان می‌کنیم."),
    "ready": ("order", "سرویس آماده شد", "🎉 سرویس شما آماده است\n\nاز «سرویس‌های من» بازش کنید و همین حالا وصل شوید."),
    "filled": ("order", "کیف پول شارژ شد", "💰 کیف پول شما شارژ شد\n\n💰 مبلغ: {amount} تومان"),
    "chain": ("order", "رمزارز تأیید شد", "✅ پرداخت شما تأیید شد\n\n🪙 تراکنش شما با سفارش تطبیق داده شد."),
    "linked": ("order", "تلگرام وصل شد", "🎉 تلگرام شما وصل شد\n\nاز این پس خرید، تمدید و هشدارهای سرویس همین‌جاست."),
    "ending": ("alert", "اعتبار رو به پایان", "⏳ اعتبار سرویس رو به پایان است\n\n📦 سرویس: {service}\n📅 مانده: {days} روز\n\nهمین حالا تمدید کنید تا وسط کارتان قطع نشود."),
    "ended": ("alert", "اعتبار تمام شد", "⌛ اعتبار سرویس تمام شد\n\n📦 سرویس: {service}\n\nاتصالتان قطع شده است؛ با یک تمدید دوباره وصل شوید."),
    "low": ("alert", "حجم رو به پایان", "📊 حجم سرویس رو به پایان است\n\n📦 سرویس: {service}\n📊 مصرف: {used}%\n\nپیش از آنکه وسط کارتان قطع شود، حجم بیشتری بگیرید."),
    "empty": ("alert", "حجم تمام شد", "📊 حجم سرویس تمام شد\n\n📦 سرویس: {service}\n\nبرای ادامه، حجم یا پلن جدید تهیه کنید."),
    "renewed": ("alert", "خودکار تمدید شد", "🔄 سرویس شما خودکار تمدید شد\n\n📦 سرویس: {service}\n💰 از کیف پول: {amount} تومان"),
    "short": ("alert", "پول تمدید کم است", "⚠️ موجودی برای تمدید خودکار کافی نیست\n\n📦 سرویس: {service}\n💰 مبلغ لازم: {amount} تومان\n\nکیف پول را شارژ کنید تا سرویس قطع نشود."),
    "stars": ("order", "پرداخت با استارز", "✅ پرداخت شما تأیید شد\n\n⭐ {count} استارز دریافت شد."),
    "drip": ("camp", "هدیهٔ روزانهٔ کانال", "🎁 اکانت رایگان امروز\n\nلینک را بردارید و همین حالا وصل شوید:\n{link}\n\nاین اکانت کوتاه‌مدت و برای همهٔ اعضای کانال است."),
    "nobuy": ("camp", "کاربر بدون خرید", "🎁 هنوز وصل نشده‌اید؟\n\nاز بین پلن‌ها یکی حتماً به کار شما می‌آید.\n\nاگر برای انتخاب مردد هستید، به پشتیبانی بنویسید تا راهنمایی‌تان کنیم."),
    "unpaid": ("camp", "فاکتور پرداخت‌نشده", "🎁 سفارشتان نیمه‌کاره ماند\n\n💎 پلن: {plan}\n\nفقط یک قدم مانده بود؛ از «خرید سرویس» دوباره ثبتش کنید."),
    "after": ("camp", "پیگیری بعد از خرید", "🎁 از سرویستان راضی هستید؟\n\nاگر چیزی آن‌طور که باید نیست، همین‌جا بگویید تا درستش کنیم."),
    "tested": ("camp", "پایان اکانت تست", "🎁 اکانت تست شما تمام شد\n\nاگر راضی بودید، نگذارید اتصالتان قطع بماند؛ پلن خودتان را انتخاب کنید."),
    "asktest": ("camp", "پرسش از اکانت تست", "🧪 اکانت تست را امتحان کردید؟\n\nوصل شدید؟ اگر جایی گیر کرده‌اید، با هم درستش می‌کنیم."),
    "gift": ("camp", "پورسانت دعوت", "🎉 جایزهٔ زیرمجموعه‌گیری\n\n💰 جایزه: {amount} تومان\nیکی از دوستانتان خرید کرد و سهم شما رسید."),
    "cashback": ("camp", "کش‌بک شارژ", "💰 کش‌بک شارژ کیف پول\n\n🎁 هدیهٔ شما: {amount} تومان\nبه موجودی شما اضافه شد."),
}
SLOT = re.compile(r"\{([a-z]+)\}")
LIMIT = 700


def slots(key):
    return list(dict.fromkeys(SLOT.findall(WORDS[key][2])))


def written(c, key):
    """The text in force, with its {places} still open."""
    import growth

    own = growth.load(c).words.get(key)
    if not own:
        return WORDS[key][2]
    # The mark in front decides which buttons come under a message, so it is always there.
    mark = WORDS[key][2].split(" ", 1)[0]
    return own if own.startswith(mark) else f"{mark} {own}"


def say(c, key, **values):
    """As plain text, for a message written ahead of time."""
    return SLOT.sub(lambda m: str(values.get(m[1], m[0])), written(c, key))


def screen(c, key, **values):
    """As the first part of a screen: a bold title, then the rest."""
    text = SLOT.sub(lambda m: f"<b>{html.escape(str(values[m[1]]))}</b>" if m[1] in values else m[0], html.escape(written(c, key)))
    head, _, rest = text.partition("\n")
    # One bold inside another is refused.
    head = head.replace("<b>", "").replace("</b>", "")
    mark, _, title = head.partition(" ")
    return f"{mark} <b>{title}</b>" + ("\n\n" + rest.strip() if rest.strip() else "")


def ready(c, plan):
    """The news that a service is ready, with what the owner says to buyers of its plan."""
    return say(c, "ready") + ("\n\n" + plan["after"].strip() if plan.get("after", "").strip() else "")


def wrong(key, text):
    """What is wrong with the owner's text, or ""."""
    if len(text) > LIMIT:
        return f"متن حداکثر {LIMIT} حرف باشد."
    if len(text.split("\n")[0]) > 80:
        return "خط اول عنوان است؛ آن را کوتاه‌تر (تا 80 حرف) بنویسید."
    odd = [x for x in re.findall(r"\{([^{}]*)\}", text) if x not in slots(key)]
    return "این جای‌خالی شناخته نشد: {" + odd[0] + "}" if odd else ""
