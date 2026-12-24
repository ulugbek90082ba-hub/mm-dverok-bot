"""Instagram API (Instagram Login) bilan ishlash."""
import hashlib
import hmac
import logging
import time

import httpx

from . import config, db

log = logging.getLogger("ig")
_http = httpx.AsyncClient(timeout=30)


FB_GRAPH = "https://graph.facebook.com/v23.0"
DEFAULT_IG_ID = "17841463312960554"  # mm.dverok


def _clean(t: str) -> str:
    return "".join((t or "").split()).strip("\"'")


def user_token() -> str:
    return _clean(db.kv_get("ig_token") or config.IG_ACCESS_TOKEN)


def fb_mode() -> bool:
    """Facebook orqali olingan kalit (EAA...) bo'lsa graph.facebook.com ishlatiladi."""
    return user_token().startswith("EAA")


def token() -> str:
    if fb_mode():
        return db.kv_get("fb_page_token") or user_token()
    return user_token()


def base() -> str:
    return FB_GRAPH if fb_mode() else config.IG_GRAPH


def ig_id() -> str:
    return "me" if not fb_mode() else (db.kv_get("fb_ig_id") or DEFAULT_IG_ID)


def msg_path() -> str:
    if db.kv_get("msg_path_ok"):
        return db.kv_get("msg_path_ok")
    if fb_mode():
        return f"{db.kv_get('fb_page_id') or 'me'}/messages"
    return "me/messages"


def dry_run() -> bool:
    """Telegram'dagi /jonli yoki /sinovrejim buyrug'i Render sozlamasidan ustun."""
    v = db.kv_get("dry_run")
    return config.DRY_RUN if v is None else bool(v)


def token_info() -> str:
    t = user_token()
    return f"turi {t[:4]}…, uzunligi {len(t)}" if t else "kalit yo'q"


def verify_signature(body: bytes, header: str | None) -> bool:
    if not config.IG_APP_SECRET:
        return True  # sozlanmagan bo'lsa tekshirmaymiz (faqat sinov uchun)
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(config.IG_APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[7:])


class IGError(Exception):
    pass


def _check(r, path: str):
    # Xato matnida URL (va unda token) ko'rinmasligi uchun o'zimiz xato yasaymiz
    if r.status_code >= 400:
        raise IGError(f"Instagram {path}: {r.status_code} {r.text[:300]}")


async def _get(path: str, _tok: str | None = None, **params):
    params["access_token"] = _tok or token()
    r = await _http.get(f"{base()}/{path}", params=params)
    _check(r, path)
    return r.json()


async def _post(path: str, json_body=None, **params):
    params["access_token"] = token()
    r = await _http.post(f"{base()}/{path}", params=params, json=json_body)
    if r.status_code >= 400:
        log.error("IG POST %s -> %s %s", path, r.status_code, r.text[:500])
    _check(r, path)
    return r.json()


async def _setup_fb():
    """Facebook kaliti: sahifani, uning kalitini va Instagram ID'ni topamiz."""
    data = await _get("me/accounts", _tok=user_token(),
                      fields="id,name,access_token,instagram_business_account{id,username}", limit=100)
    pages = data.get("data", [])
    chosen = next((p for p in pages if (p.get("instagram_business_account") or {}).get("id") == DEFAULT_IG_ID), None)
    chosen = chosen or next((p for p in pages if p.get("instagram_business_account")), None)
    if chosen:
        db.kv_set("fb_page_id", chosen["id"])
        db.kv_set("fb_page_token", chosen["access_token"])
        db.kv_set("fb_ig_id", chosen["instagram_business_account"]["id"])
        log.info("Facebook sahifa: %s", chosen.get("name"))
        try:  # Direct xabarlar kelishi uchun ilovani sahifaga obuna qilamiz
            r = await _http.post(f"{FB_GRAPH}/{chosen['id']}/subscribed_apps",
                                 params={"subscribed_fields": "messages,feed", "access_token": chosen["access_token"]})
            log.info("subscribed_apps: %s %s", r.status_code, r.text[:200])
        except Exception as e:
            log.warning("subscribed_apps xatosi: %s", e)
        return chosen.get("name")
    log.warning("Sahifalar topilmadi (%d ta), foydalanuvchi kaliti bilan ishlaymiz", len(pages))
    return None


async def me():
    if fb_mode():
        page = None
        try:
            page = await _setup_fb()
        except Exception as e:
            log.warning("me/accounts xatosi: %s", e)
        try:
            res = await _get(ig_id(), fields="id,username")
        except IGError:
            if token() == user_token():
                raise
            res = await _get(ig_id(), _tok=user_token(), fields="id,username")
            db.kv_set("fb_page_token", None)  # saqlangan eski sahifa kaliti yaramay qolgan
        res["page"] = page
        return res
    return await _get("me", fields="user_id,username")


async def list_media(limit=25):
    data = await _get(f"{ig_id()}/media", fields="id,caption,media_type,media_url,permalink,timestamp", limit=limit)
    return data.get("data", [])


async def havola_id(code: str, pages: int = 10) -> dict | None:
    """Instagram havolasidagi kod (reel/p/tv) bo'yicha postni topadi."""
    data = await _get(f"{ig_id()}/media", fields="id,permalink,timestamp", limit=100)
    for page in range(pages):
        for m in data.get("data", []):
            if f"/{code}/" in (m.get("permalink") or "") + "/":
                return m
        nxt = (data.get("paging") or {}).get("next")
        if not nxt or page == pages - 1:
            return None
        r = await _http.get(nxt)
        _check(r, "media")
        data = r.json()
    return None


async def get_media(media_id: str):
    return await _get(media_id, fields="id,caption,media_type,media_url,thumbnail_url,permalink,timestamp")


async def get_user(igsid: str):
    try:
        return await _get(igsid, fields="username,name")
    except Exception:
        return {}


async def download(url: str) -> bytes:
    r = await _http.get(url, follow_redirects=True, timeout=120)
    _check(r, "download")
    return r.content


async def reply_comment(comment_id: str, text: str):
    if dry_run():
        return {"dry_run": True}
    return await _post(f"{comment_id}/replies", message=text)


async def delete_comment(comment_id: str):
    r = await _http.delete(f"{base()}/{comment_id}", params={"access_token": token()})
    _check(r, "komment o'chirish")


async def _send_message(body: dict):
    """Direct yuborish. Facebook kalitida sahifa topilmasa, boshqa yo'llarni ham sinaymiz."""
    paths = [msg_path()]
    if fb_mode():
        alt = f"{ig_id()}/messages"
        if alt not in paths:
            paths.append(alt)
    last = None
    for p in paths:
        try:
            res = await _post(p, json_body=body)
            if p != paths[0]:
                db.kv_set("msg_path_ok", p)
            return res
        except IGError as e:
            last = e
    raise last


LIMIT = 950  # Instagram 1000 belgidan uzun xabarni qabul qilmaydi


def _split(text: str, n: int = LIMIT) -> list[str]:
    """Uzun matnni gap/qator chegarasida bo'laklarga bo'ladi."""
    text = text.strip()
    parts = []
    while len(text) > n:
        cut = max(text.rfind("\n", 0, n), text.rfind(". ", 0, n), text.rfind("! ", 0, n), text.rfind("? ", 0, n))
        if cut < n // 2:
            cut = text.rfind(" ", 0, n)
        if cut <= 0:
            cut = n - 1
        parts.append(text[:cut + 1].strip())
        text = text[cut + 1:].strip()
    if text:
        parts.append(text)
    return parts


async def private_reply(comment_id: str, text: str):
    """Komment yozgan odamga Direct'ga xabar (har bir kommentga 1 marta, 7 kun ichida)."""
    if dry_run():
        return {"dry_run": True}
    # komment uchun faqat 1 ta xabar ruxsat: uzun bo'lsa qisqartiramiz
    text = _split(text)[0] if len(text) > LIMIT else text
    res = await _send_message({"recipient": {"comment_id": comment_id}, "message": {"text": text}})
    if res.get("message_id"):
        db.mark_sent(res["message_id"])
    return res


async def send_dm(igsid: str, text: str):
    if dry_run():
        return {"dry_run": True}
    res = {}
    for part in _split(text):
        res = await _send_message({"recipient": {"id": igsid}, "message": {"text": part}})
        if res.get("message_id"):
            db.mark_sent(res["message_id"])
    return res


async def refresh_token_if_needed():
    """Uzoq muddatli token 60 kun yashaydi. Har 7 kunda yangilaymiz."""
    if fb_mode():
        return  # sahifa kaliti muddatsiz; Facebook kalitini bu yo'l bilan yangilab bo'lmaydi
    last = db.kv_get("ig_token_refreshed", 0)
    if time.time() - last < 7 * 86400:
        return
    r = await _http.get(
        "https://graph.instagram.com/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": user_token()},
    )
    if r.status_code == 200 and r.json().get("access_token"):
        db.kv_set("ig_token", r.json()["access_token"])
        db.kv_set("ig_token_refreshed", time.time())
        log.info("Instagram token yangilandi")
    else:
        log.error("Token yangilanmadi: %s %s", r.status_code, r.text[:300])
        raise RuntimeError(f"Instagram token yangilanmadi: {r.status_code}")


async def subscribe_webhooks() -> str:
    """Ilova sozlamalariga webhook'ni o'zimiz yozamiz (egasi qo'lda qilmasin)."""
    if not config.IG_APP_SECRET:
        return "IG_APP_SECRET yo'q"
    r = await _http.post(
        f"{FB_GRAPH}/{config.IG_APP_ID}/subscriptions",
        params={
            "object": "instagram",
            "callback_url": f"{config.PUBLIC_URL}/webhook",
            "fields": "comments,messages",
            "verify_token": config.WEBHOOK_VERIFY_TOKEN,
            "include_values": "true",
            "access_token": f"{config.IG_APP_ID}|{config.IG_APP_SECRET}",
        },
    )
    if r.status_code >= 400:
        raise IGError(f"webhook obunasi: {r.status_code} {r.text[:300]}")
    return "ok"


async def conversations_since(since_ts: float, max_pages: int = 30) -> dict:
    """Direct suhbatlarini sanaydi: since_ts dan keyin yangilangan va yangi boshlangan."""
    from datetime import datetime
    def ts(x):
        return datetime.strptime(x[:19], "%Y-%m-%dT%H:%M:%S").timestamp()
    paths = [f"{ig_id()}/conversations", "me/conversations"]
    last_err = None
    for path in paths:
        try:
            params = {"platform": "instagram", "limit": 50,
                      "fields": "updated_time,messages.limit(100){created_time,from}"}
            updated, new, own = 0, 0, ig_id()
            page = 0
            data = await _get(path, **params)
            while True:
                stop = False
                for c in data.get("data", []):
                    if ts(c["updated_time"]) < since_ts:
                        stop = True
                        break
                    updated += 1
                    msgs = (c.get("messages") or {}).get("data", [])
                    if msgs and len(msgs) < 100 and ts(msgs[-1]["created_time"]) >= since_ts:
                        new += 1
                page += 1
                nxt = (data.get("paging") or {}).get("next")
                if stop or not nxt or page >= max_pages:
                    break
                r = await _http.get(nxt)
                _check(r, "conversations")
                data = r.json()
            return {"updated": updated, "new": new}
        except IGError as e:
            last_err = e
    raise last_err


def direct_yopiq(e: Exception) -> bool:
    """Egasi Instagram sozlamasida "Разрешить доступ к сообщениям"ni o'chirganmi."""
    s = str(e).lower()
    return "disabled access" in s or "2534041" in s


async def recent_threads(since_ts: float, max_pages: int = 10) -> list[dict]:
    """since_ts dan keyin yangilangan Direct suhbatlari, xabarlari bilan (yangisi birinchi)."""
    from datetime import datetime
    yollar = [f"{ig_id()}/conversations"]
    if fb_mode() and db.kv_get("fb_page_id"):
        yollar.append(f"{db.kv_get('fb_page_id')}/conversations")
    yollar.append("me/conversations")
    toliq = "updated_time,messages.limit(20){id,created_time,from,message,attachments,shares}"
    oddiy = "updated_time,messages.limit(20){id,created_time,from,message}"
    xatolar = []
    # ba'zi kalitlarda ayrim maydon yoki katta so'rov rad etiladi: soddarog'ini ham sinaymiz
    for path, fields, limit in [(p, f, n) for p in dict.fromkeys(yollar) for f, n in ((toliq, 20), (oddiy, 5))]:
        try:
            out = []
            data = await _get(path, platform="instagram", limit=limit, fields=fields)
            for page in range(max_pages):
                for c in data.get("data", []):
                    msgs = (c.get("messages") or {}).get("data", [])
                    for m in msgs:
                        m["ts"] = datetime.strptime(m["created_time"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
                    msgs.sort(key=lambda m: m["ts"], reverse=True)
                    if msgs and msgs[0]["ts"] >= since_ts:
                        out.append({"id": c.get("id"), "messages": msgs})
                    elif c.get("updated_time") and datetime.strptime(
                            c["updated_time"], "%Y-%m-%dT%H:%M:%S%z").timestamp() < since_ts:
                        return out
                nxt = (data.get("paging") or {}).get("next")
                if not nxt or page == max_pages - 1:
                    return out
                r = await _http.get(nxt)
                _check(r, "conversations")
                data = r.json()
            return out
        except IGError as e:
            xatolar.append(str(e))
            if direct_yopiq(e):
                raise
    raise IGError("\n".join(dict.fromkeys(xatolar)))


async def recent_comments(pages: int = 3) -> list[dict]:
    """Oxirgi ~30 ta postning kommentlari (javoblari bilan). Har biriga media_id qo'shiladi."""
    out = []
    data = await _get(f"{ig_id()}/media", limit=10, fields=(
        "id,comments.limit(50){id,text,timestamp,username,from,hidden,"
        "replies.limit(50){id,text,timestamp,username,from,hidden}}"))
    for page in range(pages):
        for m in data.get("data", []):
            for c in (m.get("comments") or {}).get("data", []):
                out.append({**c, "media_id": m["id"]})
        nxt = (data.get("paging") or {}).get("next")
        if not nxt or page == pages - 1:
            break
        r = await _http.get(nxt)
        _check(r, "comments")
        data = r.json()
    return out


async def post_comments(media_id: str, pages: int = 3) -> list[dict]:
    """Bitta postning (masalan reklama nusxasining) kommentlari."""
    data = await _get(f"{media_id}/comments", limit=50, fields=(
        "id,text,timestamp,username,from,hidden,replies.limit(50){id,text,timestamp,username,from,hidden}"))
    out = []
    for page in range(pages):
        out += [{**c, "media_id": media_id} for c in data.get("data", [])]
        nxt = (data.get("paging") or {}).get("next")
        if not nxt or page == pages - 1:
            break
        r = await _http.get(nxt)
        _check(r, "comments")
        data = r.json()
    return out


KERAKLI = ["pages_show_list", "instagram_basic", "instagram_manage_messages", "instagram_manage_comments",
           "pages_manage_metadata", "pages_read_engagement"]


BLOK = ("🔒 Meta botning ilovasini vaqtincha bloklagan: dasturchi akkauntini tasdiqlash kerak. "
        "Kalit almashtirish yordam bermaydi.\n\n"
        "Kompyuterda developers.facebook.com/apps ni oching → o'sha Facebook profili bilan kiring → "
        "\"Подтвердить аккаунт\".\n"
        "Ochilgach, bot o'zi xabar beradi va oxirgi 24 soatdagi javobsiz lidlarga yozadi. "
        "Ungacha Direct va kommentlarga o'zingiz javob bering.")


def bloklangan(e) -> bool:
    """Meta butun ilovani bloklagan (API access blocked)."""
    return "5258005" in str(e) or "api access blocked" in str(e).lower()


async def tashxis() -> str:
    """Kalit nima uchun ishlamayotganini oddiy tilda aytadi (kalitning o'zi ko'rsatilmaydi)."""
    if not fb_mode():
        return f"Kalit: {token_info()} (Facebook kaliti emas)"
    out, t = [], user_token()

    async def sora(path, **p):
        try:
            return await _get(path, _tok=t, **p), ""
        except IGError as e:
            return None, str(e)[:250]
        except Exception as e:
            return None, type(e).__name__
    d, x = await sora("me", fields="id,name")
    if d is None:
        if bloklangan(x):
            return BLOK
        return f"❌ Kalit yaroqsiz (muddati tugagan yoki bekor qilingan).\n{x}"
    out.append(f"✅ Kalit tirik, profil: {d.get('name') or 'nomi berilmadi'}")
    d, x = await sora(DEFAULT_IG_ID, fields="id,username")
    out.append(f"✅ Instagram: @{d.get('username')}" if d else f"❌ mm.dverok ko'rinmayapti: {x}")
    try:
        n = len(await recent_threads(time.time() - 7 * 86400, max_pages=1))
        out.append(f"✅ Direct ochiq ({n} ta suhbat ko'rindi)")
    except Exception as e:
        out.append(f"❌ Direct o'qilmadi: {e if isinstance(e, IGError) else type(e).__name__}")
    if not any(q.startswith("❌") for q in out):
        return "\n".join(out + ["👍 Hammasi joyida."])  # sahifa ruxsatlari bu holda kerak emas
    d, x = await sora("me/permissions")
    if d:
        bor = {p.get("permission") for p in d.get("data", []) if p.get("status") == "granted"}
        yoq = [k for k in KERAKLI if k not in bor]
        out.append("❌ Yetishmayotgan ruxsatlar: " + ", ".join(yoq) if yoq else "✅ Hamma ruxsatlar joyida")
    else:
        out.append(f"⚠️ Ruxsatlarni ko'rib bo'lmadi: {x}")
    d, x = await sora("me/accounts", fields="id,name,instagram_business_account{id,username}", limit=100)
    if d is None:
        out.append(f"⚠️ Sahifalarni ko'rib bo'lmadi: {x}")
    elif not d.get("data"):
        out.append("❌ Bu profil bitta ham Facebook sahifani ko'rmayapti")
    else:
        for p in d["data"]:
            i = p.get("instagram_business_account") or {}
            out.append(f"• Sahifa: {p.get('name')} → Instagram: {('@' + i['username']) if i.get('username') else i.get('id') or 'ulanmagan'}")
        if not any((p.get("instagram_business_account") or {}).get("id") == DEFAULT_IG_ID for p in d["data"]):
            out.append("❌ mm.dverok bu sahifalarning birortasiga ulanmagan ko'rinadi")
    return "\n".join(out)
