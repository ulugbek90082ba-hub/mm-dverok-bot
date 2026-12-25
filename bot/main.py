"""MM DVEROK Instagram bot: kommentlar va Direct xabarlarga darhol, individual javob."""
import asyncio
import logging
import re
import time

from fastapi import FastAPI, Request, Response
from fastapi.responses import PlainTextResponse

from . import brain, config, crm, db, eslatma, ig, ilova, media, mijoz, nazorat, reklama, telegram

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # so'rov URL'larida token bor, log'ga chiqmasin
logging.getLogger("httpcore").setLevel(logging.WARNING)
log = logging.getLogger("main")
app = FastAPI()
app.include_router(ilova.router)

DM_DEBOUNCE = 2.0  # lid ketma-ket bir nechta xabar yozsa, bittaga jamlab javob beramiz
_dm_buffers: dict[str, list[dict]] = {}
_dm_yuborilyapti: set[str] = set()  # javobi yuborilayotgan lidlar: bu paytda to'xtatsak, javob ikki marta ketardi
_dm_tasks: dict[str, asyncio.Task] = {}
_bg: set[asyncio.Task] = set()


def _spawn(coro):
    t = asyncio.create_task(coro)
    _bg.add(t)
    t.add_done_callback(_bg.discard)
    return t


def _has_words(text: str) -> bool:
    """Faqat smaylik / tag bo'lmagan matn."""
    stripped = re.sub(r"@[\w.]+", "", text or "")
    return bool(re.search(r"[0-9A-Za-zА-Яа-яЎўҚқҒғҲҳЁёʻʼ']", stripped))


async def _auto_webhooks():
    if not config.IG_APP_SECRET:
        return
    await asyncio.sleep(15)  # server tekshiruvga javob bera oladigan bo'lsin
    try:
        await ig.subscribe_webhooks()
        await telegram.send("📡 Webhook ulandi: kommentlar va Direct xabarlar endi botga keladi.")
    except Exception as e:
        log.error("Webhook ulanmadi: %s", e)
        await telegram.send(f"⚠️ Webhook ulanmadi: {e}")


@app.on_event("startup")
async def startup():
    try:
        me = await ig.me()
        db.kv_set("own_id", str(me.get("user_id") or me.get("id")))
        db.kv_set("own_username", me.get("username"))
        log.info("Instagram: @%s", me.get("username"))
        # muvaffaqiyatli ulanishda egani bezovta qilmaymiz (faqat log)
    except Exception as e:
        log.error("Instagramga ulanib bo'lmadi: %s", e)
        if ig.bloklangan(e):
            await nazorat.blok_ogoh()
        else:
            await telegram.send("🚨 Bot Instagram'ga ulana olmayapti, lidlarga javob yozilmaydi.\n\n"
                                f"{await ig.tashxis()}\n\nShu xabarni skrinshot qilib Claude'ga yuboring.")
    _spawn(_auto_webhooks())
    _spawn(_resend_missed())
    _spawn(media.poll_new_media_forever())
    _spawn(telegram.commands_forever())
    _spawn(telegram.evening_report_forever())
    _spawn(mijoz.forever(telegram.send))
    _spawn(ilova.forever())
    _spawn(ilova.ertalab())
    _spawn(eslatma.forever(telegram.send))
    _spawn(crm.kunlik(telegram.send))
    _spawn(nazorat.forever(answer_dm, _dm_band, handle_comment))
    # Har yangilanishda xabar yubormaymiz. Faqat bot tez-tez qayta ishga tushsa (nosozlik) ogohlantiramiz.
    now = time.time()
    starts = [t for t in (db.kv_get("starts") or []) if now - t < 1800] + [now]
    db.kv_set("starts", starts)
    if len(starts) >= 6 and now - (db.kv_get("restart_warn") or 0) > 3600:
        db.kv_set("restart_warn", now)
        await telegram.send("⚠️ Bot 30 daqiqada ko'p marta qayta ishga tushdi. Claude'ga ayting.")


@app.get("/")
async def health():
    return {"ok": True}


@app.get("/privacy")
async def privacy():
    # Meta ilovasini "Live" rejimga o'tkazish uchun maxfiylik siyosati sahifasi kerak
    return PlainTextResponse(
        "MM DVEROK maxfiylik siyosati. Biz Instagram orqali yozilgan xabar va kommentlarni faqat mijozga javob "
        "berish va buyurtmani rasmiylashtirish uchun ishlatamiz. Ma'lumotlar uchinchi shaxslarga sotilmaydi. "
        f"Ma'lumotlaringizni o'chirish uchun qo'ng'iroq qiling: {config.PHONE}."
    )


@app.get("/webhook")
async def verify(request: Request):
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") in (config.WEBHOOK_VERIFY_TOKEN, "mmdverok2026"):
        return PlainTextResponse(p.get("hub.challenge", ""))
    return Response(status_code=403)


@app.post("/webhook")
async def receive(request: Request):
    body = await request.body()
    if not ig.verify_signature(body, request.headers.get("x-hub-signature-256")):
        log.warning("Imzo noto'g'ri, rad etildi")
        return Response(status_code=403)
    payload = await request.json()
    for entry in payload.get("entry", []):
        own_id = str(entry.get("id") or db.kv_get("own_id") or "")
        for change in entry.get("changes", []):
            if change.get("field") == "comments":
                _spawn(handle_comment(change.get("value", {}), own_id))
        for ev in entry.get("messaging", []):
            _spawn(handle_messaging(ev, own_id))
    return {"ok": True}  # Instagram'ga darhol javob qaytaramiz, ish fonda davom etadi


# ---------------- KOMMENTLAR ----------------
async def handle_comment(v: dict, own_id: str):
    javob_ketdi = False
    try:
        cid = v.get("id")
        frm = v.get("from", {})
        username = frm.get("username", "")
        text = v.get("text", "")
        rek = reklama.top(media_id=(v.get("media") or {}).get("id"), ad_id=(v.get("media") or {}).get("ad_id"))
        reklama.organ(v.get("media") or {})
        media_id = rek["post"] if rek else reklama.asl((v.get("media") or {}).get("id"))
        if db.kv_get("paused"):
            return  # "ko'rilgan" deb belgilamaymiz: /davom dan keyin nazorat topib javob beradi
        if not cid or not db.first_time(f"c:{cid}"):
            return
        if str(frm.get("id")) == own_id or username == db.kv_get("own_username"):
            return  # o'zimizning komment
        if not _has_words(text):
            return
        t0 = time.time()
        m = await media.ensure_analyzed(media_id) if media_id else None
        thread = f"c:{username}:{media_id}"
        hist = db.get_history(thread)
        res = await brain.make_reply("comment", username, text, m, hist, reklama.izoh(rek))
        db.add_history(thread, "user", text)
        if res["skip"] or not res["reply"].strip():
            return
        await ig.reply_comment(cid, res["reply"])
        javob_ketdi = True
        db.add_history(thread, "assistant", res["reply"])
        dm_sent = ""
        if config.PRIVATE_REPLY and res["is_lead"] and res["dm_text"].strip():
            try:
                r = await ig.private_reply(cid, res["dm_text"])
                if r.get("recipient_id"):
                    db.kv_set(f"thread_media:{r['recipient_id']}", media_id)
                    db.kv_set(f"thread_reklama:{r['recipient_id']}", rek["ads"][0] if rek else None)
                    db.add_history(f"dm:{r['recipient_id']}", "assistant", res["dm_text"])
                dm_sent = f"\n📩 Direct'ga ham yozildi: {res['dm_text']}"
            except Exception as e:
                log.warning("Direct'ga shaxsiy javob ketmadi: %s", e)
        await _report("komment", username, text, res, m, time.time() - t0, extra=dm_sent)
    except Exception as e:
        log.exception("Komment xatosi: %s", e)
        n = (db.kv_get(f"komment_urinish:{v.get('id')}") or 0) + 1
        db.kv_set(f"komment_urinish:{v.get('id')}", n)
        qayta = not javob_ketdi and n < 3
        if qayta:  # nazorat keyingi tekshiruvda yana urinadi
            db.q("DELETE FROM seen WHERE key=?", (f"c:{v.get('id')}",))
        await telegram.send(f"⚠️ Kommentga javob berib bo'lmadi (@{v.get('from', {}).get('username')}): "
                            f"{v.get('text')}\nXato: {e}"
                            + ("\n🔁 10 daqiqa ichida qayta urinaman." if qayta else ""))


# ---------------- DIRECT ----------------
async def handle_messaging(ev: dict, own_id: str):
    msg = ev.get("message")
    sender = str(ev.get("sender", {}).get("id", ""))
    ref = ev.get("referral") or (msg or {}).get("referral") or (ev.get("postback") or {}).get("referral")
    if ref and sender and sender != own_id and not (msg or {}).get("is_echo"):
        _reklamadan(sender, ref)
        if msg:
            msg["_reklama"] = True
    if not msg:
        return
    recipient = str(ev.get("recipient", {}).get("id", ""))
    mid = msg.get("mid", "")
    if msg.get("is_echo") or sender == own_id:
        # Bizning tomondan ketgan xabar. Bot yubormagan bo'lsa — egasi o'zi yozgan: suhbatni egasiga qoldiramiz.
        await asyncio.sleep(3)  # bot yuborgan xabar 'sent' jadvaliga yozilib ulgurishi uchun
        if mid and not db.was_sent_by_bot(mid) and recipient:
            db.set_takeover(f"dm:{recipient}", config.OWNER_TAKEOVER_HOURS)
            if msg.get("text"):
                db.add_history(f"dm:{recipient}", "assistant", msg["text"])
        return
    if not mid or not db.first_time(f"m:{mid}"):
        return
    _dm_buffers.setdefault(sender, []).append(msg)
    old = _dm_tasks.get(sender)
    if old and not old.done() and sender not in _dm_yuborilyapti:
        old.cancel()  # yozilayotgan javob to'xtaydi, xabarlari yangisi bilan birga javob oladi
    _dm_tasks[sender] = _spawn(_answer_dm_later(sender))


def _reklamadan(sender: str, ref: dict):
    """Lid reklamadagi tugmani bosib yozgan: qaysi video ekanini eslab qolamiz."""
    ctx = ref.get("ads_context_data") or {}
    rek = reklama.top(ad_id=ref.get("ad_id"), media_id=ctx.get("post_id"))
    log.info("Reklamadan lid: ad_id=%s, %s", ref.get("ad_id"), rek["nomi"] if rek else "ro'yxatda yo'q")
    if rek:
        db.kv_set(f"thread_media:{sender}", rek["post"])
        db.kv_set(f"thread_reklama:{sender}", rek["ads"][0])
        db.kv_set(f"reklama_tanilmadi:{sender}", None)
    elif ref.get("ad_id"):  # yangi reklama: eski video bilan adashtirmaymiz
        db.kv_set(f"thread_media:{sender}", None)
        db.kv_set(f"thread_reklama:{sender}", None)
        db.kv_set(f"reklama_tanilmadi:{sender}", str(ref["ad_id"]))


def _dm_band(sender: str) -> bool:
    t = _dm_tasks.get(sender)
    return bool(t and not t.done())


async def _answer_dm_later(sender: str):
    try:
        await asyncio.sleep(DM_DEBOUNCE)
        while sender in _dm_yuborilyapti:  # oldingi javob ketib, suhbatga yozilib bo'lsin
            await asyncio.sleep(0.3)
    except asyncio.CancelledError:
        return
    msgs = _dm_buffers.pop(sender, [])
    if not msgs:
        return
    try:
        await answer_dm(sender, msgs)
    except asyncio.CancelledError:  # lid yana yozdi: bu xabarlar (masalan, telefon raqami) yo'qolmasin
        _dm_buffers[sender] = msgs + _dm_buffers.get(sender, [])


def _shared_media_id(msgs):
    for m in reversed(msgs):  # oxirgi yuborgan videosi
        for a in m.get("attachments", []) or []:
            p = a.get("payload") or {}
            if p.get("reel_video_id"):
                return reklama.asl(p["reel_video_id"])
            url = p.get("url") or ""
            # post ulashilsa raqami boshqa maydonda yoki havolaning asset_id sida keladi: faqat o'zimizniki bo'lsa olamiz
            for x in (p.get("ig_post_media_id"), p.get("id"), *re.findall(r"asset_id=(\d+)", url)):
                if x and (reklama.bizniki(x) or db.get_media(reklama.asl(x))):
                    return reklama.asl(x)
            rek = reklama.top(url=url)
            if rek:
                return rek["post"]
            for row in db.recent_media(50):
                link = (row.get("permalink") or "").rstrip("/")
                if link and link.split("/")[-1] and link.split("/")[-1] in url:
                    return row["media_id"]
            sarlavha = _tekis(p.get("title"))
            if len(sarlavha) >= 20:  # sarlavhasi faqat bitta videomiznikiga to'g'ri kelsa
                mos = {reklama.asl(r["media_id"]) for r in db.recent_media(200)
                       if _tekis(r.get("caption"))[:60].startswith(sarlavha[:60])}
                if len(mos) == 1:
                    return mos.pop()
    return None


def _tekis(s) -> str:
    return re.sub(r"[\W_]+", " ", s or "").strip().lower()


def _tanilmadi(sender: str, msgs: list[dict]) -> str:
    """Video yoki reklama tanilmagan bo'lsa, egasiga (Claude'ga ko'rsatishi uchun) sababi. Lid matni va havola yozilmaydi."""
    qism = []
    for m in msgs:
        for a in m.get("attachments", []) or []:
            p = a.get("payload") or {}
            qism.append(f"{a.get('type')}: " + (", ".join(
                f"{k}={v}" if k.endswith("id") else f"{k}={' '.join(re.findall(r'(?<=//)[^/?]+|asset_id=[0-9]+', str(v)))}" if k == "url" else k
                for k, v in p.items()) or "bo'sh"))
    ad = db.kv_get(f"reklama_tanilmadi:{sender}")
    if ad:
        qism.append(f"reklama ad_id={ad}")
    return "\n🔎 Videosi tanilmadi (" + "; ".join(qism)[:400] + ")" if qism else ""


async def answer_dm(sender: str, msgs: list[dict]):
    thread = f"dm:{sender}"
    texts, notes = [], []
    for m in msgs:
        if m.get("text"):
            texts.append(m["text"])
        for a in m.get("attachments", []) or []:
            notes.append(f"[lid {a.get('type', 'fayl')} yubordi: {(a.get('payload') or {}).get('title', '')}]")
    text = "\n".join(texts + notes).strip()
    try:
        if db.kv_get("paused"):
            return
        # Xodim gaplashayotgan bo'lsa ham, lid yangi video yoki reklamadan so'rasa, shu video narxini aytamiz
        if db.owner_took_over(thread) and not (_shared_media_id(msgs) or any(x.get("_reklama") for x in msgs)):
            _dm_yuborilyapti.add(sender)
            db.add_history(thread, "user", text)
            await telegram.send(f"👤 Direct (@{sender}) — siz o'zingiz gaplashyapsiz, bot aralashmadi:\n{text}")
            return
        t0 = time.time()
        shared = _shared_media_id(msgs)
        m = None
        if shared:
            m = await media.ensure_analyzed(shared)
            if m:
                db.kv_set(f"thread_media:{sender}", shared)
        rek = reklama.top(ad_id=db.kv_get(f"thread_reklama:{sender}"))
        if shared and rek and rek["post"] != shared:
            rek = None  # lid boshqa videoni so'rayapti
            db.kv_set(f"thread_reklama:{sender}", None)
        if not m:
            last = db.kv_get(f"thread_media:{sender}")
            m = await media.ensure_analyzed(last) if rek and last == rek["post"] else db.get_media(last) if last else None
        user = await ig.get_user(sender)
        username = user.get("username") or sender
        extra = reklama.izoh(rek)
        for boshqa in dict.fromkeys(_shared_media_id([x]) for x in msgs):
            if boshqa and boshqa != shared:  # bir yo'la bir nechta video yuborgan
                b = await media.ensure_analyzed(boshqa) or {}
                extra += ("\nLID YANA BU VIDEONI HAM YUBORDI (uning ham narxini alohida ayt):\n"
                          f"{(b.get('analysis') or b.get('caption') or '')[:900]}\n"
                          f"SHU VIDEO NARXI: {reklama.narx(boshqa) or 'aytilmagan'}")
        if notes and not shared:
            extra += "\nLid rasm/video/post yubordi, lekin u bizning qaysi videomiz ekanini aniqlab bo'lmadi."
        res = await brain.make_reply("dm", username, text or "(bo'sh xabar)", m, db.get_history(thread), extra)
        _dm_yuborilyapti.add(sender)
        db.add_history(thread, "user", text)
        if res["skip"] or not res["reply"].strip():
            return
        await ig.send_dm(sender, res["reply"])
        log.info("Direct javob yuborildi: @%s", username)
        db.add_history(thread, "assistant", res["reply"])
        await _report("Direct", username, text, res, m, time.time() - t0, "" if m else _tanilmadi(sender, msgs))
    except Exception as e:
        _dm_yuborilyapti.add(sender)
        log.exception("Direct xatosi: %s", e)
        ok = await _fallback_dm(sender)
        db.kv_set(f"dm_ketmadi:{sender}", not ok)  # Direct ochilgach nazorat qayta urinadi
        await telegram.send(
            f"⚠️ Direct'da muammo bo'ldi ({sender}): {text}\nXato: {e}\n"
            + ("✅ Mijozga qisqa zaxira javob yuborildi, u javobsiz qolmadi." if ok
               else "❌ Zaxira javob ham ketmadi — qo'lda yozing."))
    finally:
        _dm_yuborilyapti.discard(sender)


FALLBACK = ("Assalomu alaykum! Yozganingiz uchun rahmat 🙏 Ustamiz o'zi qo'ng'iroq qilib, hammasini "
            "tushuntirib beradi va bepul o'lchab beradi. Raqamingizni va qaysi tumandan ekaningizni "
            "yozib qoldiring. Tel: {phone}")


async def _fallback_dm(sender: str) -> bool:
    """Asosiy javob ketmasa, mijoz javobsiz qolmasin: qisqa zaxira xabar."""
    try:
        await ig.send_dm(sender, FALLBACK.format(phone=config.PHONE))
        db.add_history(f"dm:{sender}", "assistant", FALLBACK.format(phone=config.PHONE))
        return True
    except Exception as e:
        log.exception("Zaxira javob ham ketmadi: %s", e)
        return False


async def _resend_missed():
    """Oldin javobsiz qolgan mijozlarga bir marta zaxira javob."""
    await asyncio.sleep(20)
    for sid in ["1194239150227678"]:
        key = f"missed_done:{sid}"
        if db.kv_get(key) or ig.dry_run():
            continue
        ok = await _fallback_dm(sid)
        db.kv_set(key, 1)
        await telegram.send(f"{'✅' if ok else '❌'} Javobsiz qolgan mijozga ({sid}) "
                            f"{'javob yuborildi' if ok else 'javob ketmadi, qo`lda yozing'}.")


async def _report(channel, username, question, res, m, secs, extra=""):
    db.log_lead(channel=channel, username=username, media_id=(m or {}).get("media_id"), question=question,
                reply=res["reply"], temperature=res["temperature"], phone=res["phone"], note=res["owner_note"])
    if res["phone"]:
        try:
            eslatma.raqam_qosh(res["phone"], username, channel, question)
        except Exception as e:
            log.error("Qo'ng'iroq eslatmasi yozilmadi: %s", e)
    icon = {"issiq": "🔥", "iliq": "🙂", "sovuq": "❄️"}.get(res["temperature"], "")
    video = f"\n🎬 Video: {m.get('permalink')}" if m and m.get("permalink") else ""
    phone = f"\n📞 RAQAM: {res['phone']} — qo'ng'iroq qiling!" if res["phone"] else ""
    await telegram.send(
        f"{icon} {channel}: @{username} ({secs:.1f} s){video}\n"
        f"❓ {question}\n💬 Javob: {res['reply']}{extra}{phone}\n📝 {res['owner_note']}"
    )
