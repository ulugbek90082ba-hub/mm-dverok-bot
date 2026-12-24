"""Egasi uchun Telegram panel: hisobotlar, bilimlar bazasi, videolar, lidlar, qonunlar va sinov."""
import asyncio
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone

import httpx

from . import config, crm, db, eslatma, ig, reklama, savdo

log = logging.getLogger("telegram")
TZ = timezone(timedelta(hours=5))
KB_PATH = os.path.join(os.path.dirname(__file__), "kb.md")

COMMANDS = [
    ("menu", "Asosiy menyu"),
    ("savdo", "Savdo qo'llanmasi: skript, aksiya, maslahatlar"),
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
    ("ulanish", "Instagram ulanishini tekshirish"),
    ("ishlar", "Ishlar rejasi (bajarilganini belgilash)"),
    ("mijozlar", "Doimiy mijozlar bazasi"),
    ("aksiya", "Aksiya xabarini barcha mijozlarga yuborish"),
    ("qosh", "Rejaga yangi ish qo'shish"),
    ("eslatma", "Eslatma qo'yish: /eslatma 2026-12-25 10:00 matn"),
]

HELP = """🤖 MM DVEROK bot paneli

📘 /savdo — savdoni kuchaytirish qo'llanmasi (skript, aksiya, maslahatlar)
📚 /baza — bilimlar bazasi: har bir mahsulot bo'yicha hamma ma'lumot
🎬 /videolar — bot tahlil qilgan videolar
👥 /lidlar — oxirgi 20 ta suhbat
📞 /raqamlar — telefon qoldirganlar
📊 /hisobot — bugungi hisobot

👥 DOIMIY MIJOZLAR
Kontaktni "Ism qlent tuman mahsulot 15.03" deb saqlang va botga ulashing (📎 → Kontakt)
/mijozlar — ro'yxat, /mijoz <raqam> — bitta mijoz
/tk <raqam> 15.03 — tug'ilgan kunini yozish, /mijozochir <raqam>
/aksiya <matn> — barcha mijozlarga aksiya xabari

📋 /ishlar — ishlar rejasi, ✅ tugma bilan belgilaysiz
➕ /qosh <matn> — rejaga yangi ish
⏰ /eslatma 2026-12-25 10:00 <matn> — eslatma qo'yish

💰 /narx — har video narxi (ko'rish va o'zgartirish)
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


async def send(text: str, chat_id: str | None = None, buttons: list[list[tuple[str, str]]] | None = None,
               javob_kut: str = ""):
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
            if javob_kut and i == len(parts) - 1:
                payload["reply_markup"] = {"force_reply": True, "input_field_placeholder": javob_kut}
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


# ---------------- VIDEO NARXI ----------------
async def narx_buyrugi(arg: str, chat_id: str):
    """/narx — ro'yxat; /narx 1 8 500 000 so'm; /narx <havola yoki video raqami> <narx>."""
    nima, _, narx = arg.partition(" ")
    narx = narx.strip()
    if not nima or not narx:
        await send("💰 TARGETDAGI VIDEOLAR NARXI\n\n" + "\n".join(
            f"{i}. {r['nomi']}: {reklama.narx(r['post']) or '❗ aytilmagan'}" for i, r in enumerate(reklama.ROYXAT, 1))
            + "\n\nO'zgartirish: /narx 1 8 500 000 so'm\nBoshqa video: /narx <video havolasi> <narx>", chat_id)
        return
    hv = re.search(r"instagram\.com/(?:[\w.]+/)?(?:reel|reels|p|tv)/([\w-]+)", nima)
    nomi, post = nima, None
    if hv:
        rek = reklama.top(url=nima)
        m = None if rek else await ig.havola_id(hv.group(1))
        post = rek["post"] if rek else reklama.asl(m["id"]) if m else None
        nomi = rek["nomi"] if rek else nima
    elif nima.isdigit() and 1 <= int(nima) <= len(reklama.ROYXAT):
        r = reklama.ROYXAT[int(nima) - 1]
        post, nomi = r["post"], r["nomi"]
    elif nima.isdigit() and len(nima) > 10:
        post = reklama.asl(nima)
        nomi = next((r["nomi"] for r in reklama.ROYXAT if r["post"] == post), None) or (
            (db.get_media(post) or {}).get("permalink") or nima)
    if not post:
        await send("Video topilmadi. Ro'yxat: /narx", chat_id)
        return
    db.kv_set(f"video_narx:{post}", narx)
    db.kv_set("narx_kutilyapti", {p: ts for p, ts in (db.kv_get("narx_kutilyapti") or {}).items() if p != str(post)})
    await send(f"✅ «{nomi}» narxi saqlandi: {narx}\nBot shu videodan yozganlarga shu narxni aytadi.", chat_id)


NARX_SAVOL = "❓ SHU VIDEONING NARXINI AYTING"
NARX_QAYTA = 12 * 3600


async def narx_sora(m: dict | None):
    """Narxi kiritilmagan video: egasidan so'raydi (bitta video uchun 12 soatda bir marta)."""
    post = str((m or {}).get("media_id") or "")
    if not post or reklama.narx(post) or time.time() - (db.kv_get(f"narx_soraldi:{post}") or 0) < NARX_QAYTA:
        return
    db.kv_set(f"narx_soraldi:{post}", time.time())
    db.kv_set("narx_kutilyapti", {**(db.kv_get("narx_kutilyapti") or {}), post: time.time()})
    nomi = next((r["nomi"] for r in reklama.ROYXAT if r["post"] == post), "")
    await send(f"{NARX_SAVOL}\n\n🎬 {nomi or _video_title(m)}\n{m.get('permalink') or ''}\n\n"
               "Necha pul va narx ichida nima bor? Shu xabarga javob qilib yozing, masalan:\n"
               "1 800 000 so'm, ruchka, petlya, dostavka, ustanovka ichida, 1 yil kafolat\n\n"
               f"Video raqami: {post}", javob_kut="Narxi va ichida nima borligi")


async def _narx_javobi(msg: dict, chat_id: str) -> bool:
    """Narx so'ralgan xabarga egasi javob yozdimi? Saqlasa True."""
    text = (msg.get("text") or "").strip()
    if not text or text.startswith("/") or not re.search(r"\d", text):
        return False
    asl = (msg.get("reply_to_message") or {}).get("text") or ""
    kutilyapti = {p: ts for p, ts in (db.kv_get("narx_kutilyapti") or {}).items() if time.time() - ts < NARX_QAYTA}
    q = re.search(r"Video raqami: (\d+)", asl) if asl.startswith(NARX_SAVOL) else None
    if q:
        post = q.group(1)
    elif not asl and len(kutilyapti) == 1 and "?" not in text and re.match(r"\d[\d .,]*(000|mln|млн|million|so.?m|сум)", text, re.I):
        post = next(iter(kutilyapti))  # "javob" tugmasini bosmay, narxni shunchaki yozgan
    else:
        return False
    await narx_buyrugi(f"{post} {text}", chat_id)
    return True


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
                                         "lidlar", "raqamlar", "hisobot", "qonunlar", "yordam", "baza", "videolar", "ishlar", "mijozlar", "savdo"}:
        t = "/" + t
    hv = re.fullmatch(r"https?://(?:www\.)?instagram\.com/(?:[\w.]+/)?(?:reel|reels|p|tv)/([\w-]+)/?(?:\?\S*)?", t)
    if hv:  # faqat havola tashlansa, post raqamini topib beramiz (target uchun kerak)
        try:
            m = await ig.havola_id(hv.group(1))
            await send(f"🔎 Video raqami: {m['id']}" if m else "Bu video @mm.dverok sahifasidan topilmadi.", chat_id)
        except Exception as e:
            await send(f"⚠️ Xato: {e}", chat_id)
        return
    if not t.startswith("/"):
        await test_reply(t, chat_id)
        return
    cmd, _, arg = t.partition(" ")
    cmd = cmd.split("@")[0].lower()
    arg = arg.strip()
    if cmd in ("/start", "/menu", "/help", "/yordam"):
        await send(HELP, chat_id, buttons=[
            [("📘 Savdo qo'llanmasi", "savdo")],
            [("📚 Baza", "baza"), ("🎬 Videolar", "videolar")],
            [("👥 Lidlar", "lidlar"), ("📞 Raqamlar", "raqamlar")],
            [("📋 Ishlar rejasi", "ishlar"), ("👥 Mijozlar", "mijozlar")],
            [("📊 Hisobot", "hisobot"), ("ℹ️ Holat", "holat")]])
    elif cmd == "/savdo":
        await send("📘 SAVDO QO'LLANMASI\nBo'limni tanlang:", chat_id, buttons=savdo.menu())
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
    elif cmd == "/narx":
        try:
            await narx_buyrugi(arg, chat_id)
        except Exception as e:
            await send(f"⚠️ Xato: {e}", chat_id)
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
    elif cmd == "/mijozlar":
        ms = crm.barchasi()
        if not ms:
            await send("Hali doimiy mijoz yo'q. Kontaktni 'Ism qlent tuman mahsulot' deb saqlab, botga ulashing.", chat_id)
        else:
            lines = [f"👥 Doimiy mijozlar: {len(ms)} ta\n"]
            for m in ms[:60]:
                tug = f" 🎂{m['tugilgan'][3:]}.{m['tugilgan'][:2]}" if m.get("tugilgan") else ""
                lines.append(f"{m['id']}. {m['ism']} — {m.get('tuman') or '-'}, {m.get('mahsulot') or '-'}{tug}")
            lines.append("\nBitta mijoz: /mijoz <raqam>")
            await send("\n".join(lines), chat_id)
    elif cmd == "/mijoz" and arg.isdigit():
        m = crm.bitta(int(arg))
        await send(crm.karta(m) if m else "Bunday mijoz yo'q", chat_id)
    elif cmd == "/mijozochir" and arg.isdigit():
        crm.ochir(int(arg))
        await send("🗑 O'chirildi", chat_id)
    elif cmd == "/tk":
        p = arg.split()
        if len(p) == 2 and p[0].isdigit() and crm.tug_qoy(int(p[0]), p[1]):
            await send(f"🎂 Yozildi. O'sha kuni soat 10:00 da tabrik tayyor bo'ladi.", chat_id)
        else:
            await send("Shunday yozing: /tk 5 15.03  (5 — mijoz raqami)", chat_id)
    elif cmd == "/aksiya" and arg:
        db.kv_set("push_pending", {"turi": "aksiya", "q": f"Aksiya: {arg}"})
        await send(f"📣 Aksiya matni:\n{arg}\n\n{len(crm.barchasi())} ta mijozga har biriga shaxsiy xabar yuboraymi?",
                   chat_id, buttons=[[("✅ Ha, yubor", "push_ok"), ("❌ Yo'q", "push_no")]])
    elif cmd == "/ulash":
        await send("Bu buyruqni YouTube guruhining ichida yozing.", chat_id)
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
    elif cmd == "/ulanish":
        await send("🔌 Instagram ulanishi:\n\n" + await ig.tashxis(), chat_id)
    elif cmd == "/holat":
        n = len(db.leads_since(time.time() - 86400))
        await send(f"Bot: {'⏸ TO`XTATILGAN' if db.kv_get('paused') else '▶️ ishlayapti'}"
                   f"{' (SINOV rejimi: Instagramga yubormaydi)' if ig.dry_run() else ''}\n"
                   f"Direct: {({'ok': '✅ ochiq', 'yopiq': '🚨 YOPIQ', 'xato': '⚠️ tekshirib bo`lmayapti'}).get(db.kv_get('direct_holat'), 'hali tekshirilmadi')}\n"
                   f"Kommentlar: {({'ok': '✅ ko`rinyapti', 'xato': '⚠️ tekshirib bo`lmayapti'}).get(db.kv_get('komment_holat'), 'hali tekshirilmadi')}\n"
                   f"Reklama kommentlari: {(lambda r: 'hali tekshirilmadi' if not r else ('✅ ' if r['ok'] == r['jami'] else '⚠️ ') + str(r['ok']) + '/' + str(r['jami']) + ' reklama ko`rinyapti')(db.kv_get('reklama_holat'))}\n"
                   f"Oxirgi 24 soatda: {n} ta suhbat\n"
                   f"Tahlil qilingan videolar: {len(db.recent_media(1000))}\n"
                   f"Qo'shimcha qonunlar: {len(db.list_rules())}", chat_id)
    else:
        await send("Bunday buyruq yo'q. /menu ni bosing.", chat_id)


async def _handle_callback(data: str, chat_id: str):
    from . import media
    if data == "savdo":
        await send("📘 SAVDO QO'LLANMASI\nBo'limni tanlang:", chat_id, buttons=savdo.menu())
    elif data.startswith("sv:"):
        await send(savdo.bolim(data[3:]), chat_id, buttons=[[("⬅️ Qo'llanma", "savdo")]])
    elif data == "baza":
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
    elif data == "crm_add":
        c = db.kv_get("crm_pending") or {}
        if not c:
            await send("Kontakt topilmadi, qaytadan ulashing.", chat_id)
            return
        p = crm.parse(c["nom"])
        i, _ = crm.qosh(p["ism"], c["tel"], p["tuman"], p["mahsulot"], p["tugilgan"])
        await send("✅ Qo'shildi\n" + crm.karta(crm.bitta(i)), chat_id)
    elif data.startswith("crm_ok:"):
        crm.touched(int(data[7:]))
        await send("✅ Belgilandi. Keyingi oylik xabar 30 kundan keyin.", chat_id)
    elif data.startswith("igpush:"):
        mid = data[7:]
        m = db.get_media(mid) or {}
        db.kv_set("push_pending", {"turi": "aksiya",
                                   "q": f"Yangi Instagram videomiz: {m.get('permalink', '')}\n"
                                        f"Video mazmuni: {(m.get('analysis') or '')[:1500]}"})
        await send(f"{len(crm.barchasi())} ta doimiy mijozga shu video haqida shaxsiy xabar yuboraymi?",
                   chat_id, buttons=[[("✅ Ha, yubor", "push_ok"), ("❌ Yo'q", "push_no")]])
    elif data == "push_ok":
        p = db.kv_get("push_pending")
        db.kv_set("push_pending", None)
        if not p:
            await send("Yuboriladigan narsa yo'q.", chat_id)
        else:
            await send("⏳ Yuborilyapti...", chat_id)
            n = await crm.hammaga(p["turi"], p["q"], lambda t, buttons=None: send(t, chat_id, buttons=buttons))
            await send(f"✅ {n} ta mijozga tayyorlandi/yuborildi.", chat_id)
    elif data == "push_no":
        db.kv_set("push_pending", None)
        await send("❌ Bekor qilindi.", chat_id)
    elif data.startswith("ish_ok:"):
        t = eslatma.done_ish(int(data[7:]))
        if t:
            await send(f"✅ Barakalla! Bajarildi: {t}", chat_id)
        text, buttons = eslatma.ishlar_text()
        await send(text, chat_id, buttons=buttons)
    elif data.startswith("qng_ok:"):
        eslatma.qongiroq_holat(int(data[7:]), "sotildi")
        await send("✅ Barakalla! Sotildi deb belgilandi.", chat_id)
    elif data.startswith("qng_no:"):
        eslatma.qongiroq_holat(int(data[7:]), "olmadi")
        await send("❌ Belgilandi, boshqa eslatmayman.", chat_id)
    elif data.startswith("qng_wait:"):
        eslatma.qongiroq_holat(int(data[9:]), "ochiq", kun=2)
        await send("🤔 Xo'p, 2 kundan keyin yana eslataman.", chat_id)
    elif data.startswith("esl_ok:"):
        await send("✅ Barakalla!", chat_id)
    elif data.startswith("esl_snz:"):
        eslatma.snooze(int(data[8:]))
        await send("⏰ Xo'p, 1 soatdan keyin yana eslataman.", chat_id)
    elif data in ("lidlar", "raqamlar", "hisobot", "holat", "ishlar", "mijozlar"):
        await _handle("/" + data, chat_id)


async def _kontakt(c: dict, chat_id: str):
    nom = " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x)
    if not crm.is_mijoz_nomi(nom):
        await send(f"Kontakt: {nom}\nDoimiy mijoz bazasiga qo'shish uchun nomida 'qlent' so'zi bo'lsin.\n"
                   f"Masalan: Ulugbek oga qlent gurlan akfa 15.03", chat_id,
                   buttons=[[("➕ Baribir qo'shish", "crm_add")]])
        db.kv_set("crm_pending", {"tel": c.get("phone_number", ""), "nom": nom})
        return
    p = crm.parse(nom)
    i, yangi = crm.qosh(p["ism"], c.get("phone_number", ""), p["tuman"], p["mahsulot"], p["tugilgan"],
                        tg_id=str(c.get("user_id") or ""))
    m = crm.bitta(i)
    tug = "" if m.get("tugilgan") else f"\n\n🎂 Tug'ilgan kunini bilsangiz: /tk {i} 15.03"
    await send(("✅ Doimiy mijozlar bazasiga qo'shildi\n" if yangi else "🔄 Mijoz yangilandi\n")
               + crm.karta(m) + tug, chat_id)


async def _guruh(msg: dict, chat_id: str) -> bool:
    """YouTube guruhi: /ulash bilan ulanadi; yangi YouTube havola kelsa egasidan so'raydi."""
    typ = msg.get("chat", {}).get("type")
    if typ not in ("group", "supergroup", "channel"):
        return False
    text = msg.get("text") or msg.get("caption") or ""
    frm = str((msg.get("from") or {}).get("id", ""))
    if text.split("@")[0].strip().lower().lstrip("/") == "ulash" and (frm == config.TELEGRAM_CHAT_ID or typ == "channel"):
        db.kv_set("yt_group", chat_id)
        # kanalda hammaga ko'rinmasin: /ulash xabarini o'chiramiz, tasdiqni egasiga yozamiz
        try:
            await _call("deleteMessage", chat_id=chat_id, message_id=msg.get("message_id"))
        except Exception:
            pass
        title = msg.get("chat", {}).get("title", "")
        await send(f"✅ '{title}' ulandi. Endi u yerga YouTube video tashlasangiz, "
                   f"bot sizdan mijozlarga yuborishni so'raydi.")
        return True
    if chat_id != db.kv_get("yt_group"):
        return True
    m = re.search(r"https?://(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/\S+", text)
    if not m and (msg.get("video") or msg.get("animation")):
        # kanalga video yuklansa: ochiq kanal bo'lsa t.me havola
        un = msg.get("chat", {}).get("username")
        link = f"https://t.me/{un}/{msg.get('message_id')}" if un else ""
        db.kv_set("push_pending", {"turi": "youtube",
                                   "q": f"Video havolasi: {link or '(havola yoq, kanalimizga taklif qil)'}\n"
                                        f"Video izohi: {text[:800]}"})
        await send(f"🎬 Kanalga yangi video tashlandi:\n{text[:300]}\n{link}\n\n{len(crm.barchasi())} ta doimiy "
                   f"mijozga har biriga shaxsiy xabar yuboraymi?",
                   buttons=[[("✅ Ha, yubor", "push_ok"), ("❌ Yo'q", "push_no")]])
        return True
    if m:
        db.kv_set("push_pending", {"turi": "youtube", "q": f"Video havolasi: {m.group(0)}\nGuruhdagi izoh: {text[:800]}"})
        await send(f"🎬 YouTube guruhida yangi video:\n{m.group(0)}\n\n{len(crm.barchasi())} ta doimiy mijozga "
                   f"har biriga shaxsiy xabar yuboraymi?",
                   buttons=[[("✅ Ha, yubor", "push_ok"), ("❌ Yo'q", "push_no")]])
    return True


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
                    msg = u.get("message") or u.get("channel_post") or (cb or {}).get("message") or {}
                    chat_id = str(msg.get("chat", {}).get("id", ""))
                    if not cb and await _guruh(msg, chat_id):
                        continue
                    if not config.TELEGRAM_CHAT_ID:
                        await send(f"Sizning chat ID: {chat_id}\nUni serverdagi TELEGRAM_CHAT_ID ga yozing.", chat_id)
                        continue
                    if chat_id != config.TELEGRAM_CHAT_ID:
                        continue  # begonalarga javob bermaymiz
                    if cb:
                        await _call("answerCallbackQuery", callback_query_id=cb["id"])
                        asyncio.create_task(_handle_callback(cb.get("data", ""), chat_id))
                    elif (msg.get("forward_origin") or {}).get("type") == "channel" or msg.get("forward_from_chat"):
                        ch = (msg.get("forward_origin") or {}).get("chat") or msg.get("forward_from_chat") or {}
                        db.kv_set("yt_group", str(ch.get("id")))
                        asyncio.create_task(send(f"✅ '{ch.get('title', '')}' kanali ulandi. Endi u yerga YouTube video "
                                                 f"tashlasangiz, bot sizdan mijozlarga yuborishni so'raydi.", chat_id))
                    elif msg.get("contact"):
                        asyncio.create_task(_kontakt(msg["contact"], chat_id))
                    elif msg.get("text") and await _narx_javobi(msg, chat_id):
                        pass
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
