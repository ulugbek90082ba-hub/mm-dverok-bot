"""Egasi uchun Telegram panel: hisobotlar, bilimlar bazasi, videolar, lidlar, qonunlar va sinov."""
import asyncio
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone

import httpx

from . import config, db, eslatma, ig

log = logging.getLogger("telegram")
TZ = timezone(timedelta(hours=5))
KB_PATH = os.path.join(os.path.dirname(__file__), "kb.md")

COMMANDS = [
    ("menu", "Asosiy menyu"),
    ("baza", "Bilimlar bazasi (mahsulotlar bo'yicha)"),
    ("videolar", "Tahlil qilingan videolar"),
    ("lidlar", "Oxirgi lidlar"),
    ("raqamlar", "Telefon raqam qoldirganlar"),
    ("hisobot", "Bugungi hisobot"),
    ("qonun", "Yangi o'zgarmas qonun qo'shish"),
    ("qonunlar", "Qo'shilgan qonunlar"),
    ("sinov", "Lid bo'lib savol berib, bot javobini ko'rish"),
    ("pauza", "Botni to'xtatish"),
    ("davom", "Botni yoqish"),
    ("holat", "Bot holati"),
    ("ishlar", "Ishlar rejasi (bajarilganini belgilash)"),
    ("qosh", "Rejaga yangi ish qo'shish"),
    ("eslatma", "Eslatma qo'yish: /eslatma 2026-12-25 10:00 matn"),
]

HELP = """🤖 MM DVEROK bot paneli

📚 /baza — bilimlar bazasi: har bir mahsulot bo'yicha hamma ma'lumot
🎬 /videolar — bot tahlil qilgan videolar
👥 /lidlar — oxirgi 20 ta suhbat
📞 /raqamlar — telefon qoldirganlar
📊 /hisobot — bugungi hisobot

📋 /ishlar — ishlar rejasi, ✅ tugma bilan belgilaysiz
➕ /qosh <matn> — rejaga yangi ish
⏰ /eslatma 2026-12-25 10:00 <matn> — eslatma qo'yish

✍️ /qonun <matn> — yangi o'zgarmas qonun qo'shish
   Masalan: /qonun Thermo 70 narxi 1 kv.m 2 500 000 so'm
📋 /qonunlar — qonunlar ro'yxati, /ochir <raqam> — o'chirish

🧪 /sinov <savol> — lid bo'lib yozib, bot qanday javob berishini ko'rish
   Masalan: /sinov 7000 kvadrati nichcha?
   Video bo'yicha: /sinov 18135173278810375 narxi qancha?
   (Shunchaki savol yozsangiz ham sinov bo'ladi)

⏸ /pauza, ▶️ /davom — botni to'xtatish/yoqish
ℹ️ /holat — bot holati
🟢 /jonli — mijozlarga o'zi yozsin, 🧪 /sinovrejim — faqat sizga ko'rsatsin"""


def _api(method):
    return f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}"


async def _call(method, **payload):
    async with httpx.AsyncClient(timeout=20) as http:
        r = await http.post(_api(method), json=payload)
        return r.json()


def _chunks(text: str, size=3900):
    """Matnni qatorlar bo'yicha bo'lib beradi (Telegram limiti 4096)."""
    out, cur = [], ""
    for line in text.split("\n"):
        while len(line) > size:
            out.append(cur) if cur else None
            cur = ""
            out.append(line[:size])
            line = line[size:]
        if len(cur) + len(line) + 1 > size:
            out.append(cur)
            cur = ""
        cur += line + "\n"
    if cur.strip():
        out.append(cur)
    return out


async def send(text: str, chat_id: str | None = None, buttons: list[list[tuple[str, str]]] | None = None):
    if not config.TELEGRAM_BOT_TOKEN:
        log.info("[telegram o'chiq] %s", text[:300])
        return
    chat_id = chat_id or config.TELEGRAM_CHAT_ID
    if not chat_id:
        return
    try:
        parts = _chunks(text) or ["(bo'sh)"]
        for i, part in enumerate(parts):
            payload = {"chat_id": chat_id, "text": part, "disable_web_page_preview": True}
            if buttons and i == len(parts) - 1:
                payload["reply_markup"] = {"inline_keyboard": [
                    [{"text": t, "callback_data": d} for t, d in row] for row in buttons]}
            res = await _call("sendMessage", **payload)
            if not res.get("ok"):
                log.error("Telegram rad etdi: %s", str(res)[:300])
                if "reply_markup" not in payload:
                    await asyncio.sleep(1)
                    res = await _call("sendMessage", **payload)
                    if not res.get("ok"):
                        log.error("Telegram qayta urinishda ham rad etdi: %s", str(res)[:300])
    except Exception as e:
        log.error("Telegramga yuborilmadi: %s", e)


# ---------------- BILIMLAR BAZASI ----------------
def kb_sections() -> list[tuple[str, str]]:
    """kb.md ni bo'limlarga ajratadi: [(sarlavha, matn), ...]"""
    text = open(KB_PATH, encoding="utf-8").read()
    sections, title, buf = [], "Umumiy ma'lumot", []
    for line in text.split("\n"):
        m = re.match(r"^(##+)\s+(.*)", line)
        if m:
            if "".join(buf).strip():
                sections.append((title, "\n".join(buf).strip()))
            title, buf = m.group(2).strip(), []
        elif not line.startswith("# "):
            buf.append(line)
    if "".join(buf).strip():
        sections.append((title, "\n".join(buf).strip()))
    return sections


def _short(title: str, n=40):
    t = re.sub(r"\s*\(.*?\)", "", title)
    t = t.split("—")[0].strip()
    return (t[:n] + "…") if len(t) > n else t


def kb_menu():
    secs = kb_sections()
    rows, row = [], []
    for i, (title, _) in enumerate(secs):
        row.append((_short(title, 28), f"kb:{i}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([("📋 Qo'shimcha qonunlar", "rules"), ("📚 Hammasi", "kb:all")])
    return rows


async def show_kb(arg: str, chat_id: str):
    secs = kb_sections()
    if arg == "all":
        for title, body in secs:
            await send(f"📌 {title}\n\n{body}", chat_id)
        await show_rules(chat_id)
        return
    i = int(arg)
    if 0 <= i < len(secs):
        title, body = secs[i]
        await send(f"📌 {title}\n\n{body}", chat_id, buttons=[[("⬅️ Baza menyusi", "baza")]])


async def show_rules(chat_id: str):
    rules = db.list_rules()
    text = ("📋 Siz Telegram orqali qo'shgan o'zgarmas qonunlar (bazadan ham ustun):\n\n"
            + "\n".join(f"{r['id']}. {r['text']}" for r in rules)) if rules else \
        "📋 Qo'shimcha qonun hali yo'q. Qo'shish: /qonun <matn>"
    await send(text, chat_id)


# ---------------- VIDEOLAR ----------------
def _video_title(m: dict) -> str:
    a = m.get("analysis") or ""
    prod = re.search(r"MAHSULOT:\s*(.+)", a)
    date = (m.get("timestamp") or "")[:10]
    return f"{date} · {(prod.group(1).strip() if prod else (m.get('caption') or 'video'))[:35]}"


async def show_videos(chat_id: str):
    vids = db.recent_media(20)
    if not vids:
        await send("🎬 Hali tahlil qilingan video yo'q.", chat_id)
        return
    await send("🎬 Tahlil qilingan videolar (oxirgi 20 ta). Batafsil ko'rish uchun bosing:", chat_id,
               buttons=[[(_video_title(v), f"v:{v['media_id']}")] for v in vids])


async def show_video(media_id: str, chat_id: str):
    m = db.get_media(media_id)
    if not m:
        await send("Video topilmadi.", chat_id)
        return
    await send(
        f"🎬 {m.get('permalink') or media_id}\nID: {media_id}\n📝 Sarlavha: {m.get('caption') or '-'}\n\n"
        f"🔎 TAHLIL:\n{m.get('analysis') or '-'}\n\n🎙 OVOZDAN MATN:\n{m.get('transcript') or '-'}",
        chat_id, buttons=[[("🔄 Qayta tahlil", f"redo:{media_id}"), ("⬅️ Videolar", "videolar")]])


# ---------------- LIDLAR / HISOBOT ----------------
def _fmt_time(ts):
    return datetime.fromtimestamp(ts, TZ).strftime("%d.%m %H:%M")


async def show_leads(chat_id: str, only_phones=False):
    rows = db.q("SELECT * FROM leads " + ("WHERE phone<>'' " if only_phones else "") +
                "ORDER BY ts DESC LIMIT 20")
    if not rows:
        await send("Hali yozuv yo'q.", chat_id)
        return
    icon = {"issiq": "🔥", "iliq": "🙂", "sovuq": "❄️"}
    lines = []
    for r in rows:
        r = dict(r)
        lines.append(f"{icon.get(r['temperature'], '')} {_fmt_time(r['ts'])} · {r['channel']} · @{r['username']}"
                     + (f"\n📞 {r['phone']}" if r["phone"] else "")
                     + f"\n❓ {r['question'][:200]}\n💬 {r['reply'][:300]}\n")
    await send(("📞 Raqam qoldirganlar:\n\n" if only_phones else "👥 Oxirgi suhbatlar:\n\n") + "\n".join(lines), chat_id)


def daily_report(since_ts: float) -> str:
    leads = db.leads_since(since_ts)
    if not leads:
        return "📊 Hisobot: bu davrda lid bo'lmadi."
    hot = [l for l in leads if l["temperature"] == "issiq"]
    phones = [l for l in leads if l["phone"]]
    by_ch = {}
    for l in leads:
        by_ch[l["channel"]] = by_ch.get(l["channel"], 0) + 1
    lines = [f"📊 Hisobot: {len(leads)} ta suhbat ("
             + ", ".join(f"{k}: {v}" for k, v in by_ch.items())
             + f"), {len(hot)} ta issiq lid, {len(phones)} ta telefon raqam."]
    if phones:
        lines.append("\n📞 Raqam qoldirganlar (qo'ng'iroq qiling):")
        lines += [f"• @{l['username']} — {l['phone']} — {l['note']}" for l in phones]
    if hot:
        lines.append("\n🔥 Issiq lidlar:")
        lines += [f"• @{l['username']} ({l['channel']}): {l['question'][:120]}" for l in hot]
    return "\n".join(lines)


# ---------------- SINOV ----------------
async def test_reply(arg: str, chat_id: str):
    from . import brain, media
    arg = arg.strip()
    if not arg:
        await send("Savolni yozing. Masalan: /sinov 7000 kvadrati nichcha?", chat_id)
        return
    m = None
    first, _, rest = arg.partition(" ")
    if first.isdigit() and len(first) > 10:
        m = await media.ensure_analyzed(first, notify=False)
        arg = rest or "narxi qancha?"
    await send("⏳ Bot javob yozyapti...", chat_id)
    t0 = time.time()
    try:
        res = await brain.make_reply("comment" if m else "dm", "sinov", arg, m, [])
        await send(f"🧪 SINOV ({time.time() - t0:.1f} s){' · video: ' + (m.get('permalink') or '') if m else ''}\n"
                   f"❓ {arg}\n\n💬 Bot javobi:\n{res['reply'] or '(javob bermaydi)'}"
                   + (f"\n\n📩 Direct'ga: {res['dm_text']}" if res.get("dm_text") else "")
                   + f"\n\n🌡 {res['temperature']} · 📝 {res['owner_note']}\n\n"
                   "Javob noto'g'ri bo'lsa: /qonun bilan to'g'ri ma'lumotni yozing.", chat_id)
    except Exception as e:
        await send(f"⚠️ Xato: {e}", chat_id)


# ---------------- BUYRUQLAR ----------------
async def _handle(text: str, chat_id: str):
    from . import media
    t = text.strip()
    # "Tahlil", "jonli" kabi buyruqni / siz yozsa ham tushunsin
    _w = t.split(" ")[0].lower()
    if not t.startswith("/") and _w in {"tahlil", "holat", "jonli", "sinovrejim", "pauza", "davom",
                                         "lidlar", "raqamlar", "hisobot", "qonunlar", "yordam", "baza", "videolar", "ishlar"}:
        t = "/" + t
    if not t.startswith("/"):
        await test_reply(t, chat_id)
        return
    cmd, _, arg = t.partition(" ")
    cmd = cmd.split("@")[0].lower()
    arg = arg.strip()
    if cmd in ("/start", "/menu", "/help", "/yordam"):
        await send(HELP, chat_id, buttons=[
            [("📚 Baza", "baza"), ("🎬 Videolar", "videolar")],
            [("👥 Lidlar", "lidlar"), ("📞 Raqamlar", "raqamlar")],
            [("📋 Ishlar rejasi", "ishlar")],
            [("📊 Hisobot", "hisobot"), ("ℹ️ Holat", "holat")]])
    elif cmd == "/baza":
        await send("📚 Bilimlar bazasi. Bo'limni tanlang:", chat_id, buttons=kb_menu())
    elif cmd == "/videolar":
        await show_videos(chat_id)
    elif cmd == "/lidlar":
        await show_leads(chat_id)
    elif cmd == "/raqamlar":
        await show_leads(chat_id, only_phones=True)
    elif cmd == "/qonun":
        if arg:
            db.add_rule(arg)
            await send(f"✅ Qonun saqlandi va darhol kuchga kirdi:\n«{arg}»", chat_id)
        else:
            await send("Qonun matnini yozing. Masalan: /qonun Thermo 70 narxi 1 kv.m 2 500 000 so'm", chat_id)
    elif cmd == "/qonunlar":
        await show_rules(chat_id)
    elif cmd == "/ochir" and arg.isdigit():
        db.delete_rule(int(arg))
        await send("🗑 Qonun o'chirildi.", chat_id)
    elif cmd == "/hisobot":
        start = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        await send(daily_report(start), chat_id)
    elif cmd == "/video" and arg:
        await show_video(arg, chat_id)
    elif cmd == "/sinov":
        await test_reply(arg, chat_id)
    elif cmd == "/pauza":
        db.kv_set("paused", True)
        await send("⏸ Bot to'xtatildi: lidlarga javob bermaydi. /davom bilan yoqasiz.", chat_id)
    elif cmd == "/davom":
        db.kv_set("paused", False)
        await send("▶️ Bot yana ishlayapti.", chat_id)
    elif cmd == "/ishlar":
        text, buttons = eslatma.ishlar_text()
        await send(text, chat_id, buttons=buttons)
    elif cmd == "/qosh" and arg:
        n = eslatma.add_ish(arg)
        await send(f"➕ Rejaga qo'shildi: {n}. {arg}", chat_id)
    elif cmd == "/eslatma":
        try:
            d, tm, txt = arg.split(" ", 2)
            ts = datetime.strptime(f"{d} {tm}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ).timestamp()
            eslatma.add_eslatma(ts, txt)
            await send(f"⏰ Eslatma qo'yildi: {d} {tm} — {txt}", chat_id)
        except Exception:
            await send("Shunday yozing: /eslatma 2026-12-25 10:00 Bankka borish", chat_id)
    elif cmd == "/tahlil":
        # /tahlil 2026-12-10  -> shu sanadan beri Direct suhbatlari
        try:
            since = datetime.strptime(arg or "2026-12-10", "%Y-%m-%d").replace(tzinfo=TZ).timestamp()
            r = await ig.conversations_since(since)
            await send(f"📊 {arg or '2026-12-10'} dan beri Direct:\n"
                       f"• Yangi boshlangan suhbatlar: {r['new']}\n"
                       f"• Jami faol suhbatlar: {r['updated']}", chat_id)
        except Exception as e:
            await send(f"⚠️ Direct'ni sanab bo'lmadi: {e}", chat_id)
    elif cmd == "/jonli":
        db.kv_set("dry_run", False)
        await send("🟢 Haqiqiy rejim yoqildi: bot mijozlarga Instagram'da o'zi javob yozadi.\n"
                   "Sinovga qaytarish: /sinovrejim", chat_id)
    elif cmd == "/sinovrejim":
        db.kv_set("dry_run", True)
        await send("🧪 Sinov rejimi: bot mijozlarga yozmaydi, javobni faqat sizga ko'rsatadi. Yoqish: /jonli", chat_id)
    elif cmd == "/holat":
        n = len(db.leads_since(time.time() - 86400))
        await send(f"Bot: {'⏸ TO`XTATILGAN' if db.kv_get('paused') else '▶️ ishlayapti'}"
                   f"{' (SINOV rejimi: Instagramga yubormaydi)' if ig.dry_run() else ''}\n"
                   f"Oxirgi 24 soatda: {n} ta suhbat\n"
                   f"Tahlil qilingan videolar: {len(db.recent_media(1000))}\n"
                   f"Qo'shimcha qonunlar: {len(db.list_rules())}", chat_id)
    else:
        await send("Bunday buyruq yo'q. /menu ni bosing.", chat_id)


async def _handle_callback(data: str, chat_id: str):
    from . import media
    if data == "baza":
        await send("📚 Bo'limni tanlang:", chat_id, buttons=kb_menu())
    elif data.startswith("kb:"):
        await show_kb(data[3:], chat_id)
    elif data == "rules":
        await show_rules(chat_id)
    elif data == "videolar":
        await show_videos(chat_id)
    elif data.startswith("v:"):
        await show_video(data[2:], chat_id)
    elif data.startswith("redo:"):
        mid = data[5:]
        db.upsert_media(mid, status="redo")
        await send("⏳ Qayta tahlil qilinyapti...", chat_id)
        await media.ensure_analyzed(mid, notify=False)
        await show_video(mid, chat_id)
    elif data.startswith("ish_ok:"):
        t = eslatma.done_ish(int(data[7:]))
        if t:
            await send(f"✅ Barakalla! Bajarildi: {t}", chat_id)
        text, buttons = eslatma.ishlar_text()
        await send(text, chat_id, buttons=buttons)
    elif data.startswith("esl_ok:"):
        await send("✅ Barakalla!", chat_id)
    elif data.startswith("esl_snz:"):
        eslatma.snooze(int(data[8:]))
        await send("⏰ Xo'p, 1 soatdan keyin yana eslataman.", chat_id)
    elif data in ("lidlar", "raqamlar", "hisobot", "holat", "ishlar"):
        await _handle("/" + data, chat_id)


async def commands_forever():
    if not config.TELEGRAM_BOT_TOKEN:
        return
    try:
        await _call("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
    except Exception as e:
        log.warning("Buyruqlar menyusi o'rnatilmadi: %s", e)
    offset = db.kv_get("tg_offset", 0)
    async with httpx.AsyncClient(timeout=70) as http:
        while True:
            try:
                r = await http.get(_api("getUpdates"), params={"offset": offset, "timeout": 50})
                data = r.json()
                if not data.get("ok"):
                    log.error("Telegram getUpdates xatosi: %s %s (TELEGRAM_BOT_TOKEN to'g'rimi?)",
                              data.get("error_code"), data.get("description"))
                    await asyncio.sleep(30)
                    continue
                for u in data.get("result", []):
                    offset = u["update_id"] + 1
                    db.kv_set("tg_offset", offset)
                    cb = u.get("callback_query")
                    msg = u.get("message") or (cb or {}).get("message") or {}
                    chat_id = str(msg.get("chat", {}).get("id", ""))
                    if not config.TELEGRAM_CHAT_ID:
                        await send(f"Sizning chat ID: {chat_id}\nUni serverdagi TELEGRAM_CHAT_ID ga yozing.", chat_id)
                        continue
                    if chat_id != config.TELEGRAM_CHAT_ID:
                        continue  # begonalarga javob bermaymiz
                    if cb:
                        await _call("answerCallbackQuery", callback_query_id=cb["id"])
                        asyncio.create_task(_handle_callback(cb.get("data", ""), chat_id))
                    elif msg.get("text"):
                        asyncio.create_task(_handle(msg["text"], chat_id))
            except Exception as e:
                log.error("Telegram buyruqlari xatosi: %s", e)
                await asyncio.sleep(5)


async def evening_report_forever():
    """Har kuni 21:00 (Toshkent) da kunlik hisobot."""
    while True:
        now = datetime.now(TZ)
        target = now.replace(hour=21, minute=0, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        await asyncio.sleep((target - now).total_seconds())
        start = target.replace(hour=0).timestamp()
        await send(daily_report(start))
