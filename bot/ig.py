"""Instagram API (Instagram Login) bilan ishlash."""
import hashlib
import hmac
import logging
import time

import httpx

from . import config, db

log = logging.getLogger("ig")
_http = httpx.AsyncClient(timeout=30)


def token() -> str:
    return db.kv_get("ig_token") or config.IG_ACCESS_TOKEN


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


async def _get(path: str, **params):
    params["access_token"] = token()
    r = await _http.get(f"{config.IG_GRAPH}/{path}", params=params)
    _check(r, path)
    return r.json()


async def _post(path: str, json_body=None, **params):
    params["access_token"] = token()
    r = await _http.post(f"{config.IG_GRAPH}/{path}", params=params, json=json_body)
    if r.status_code >= 400:
        log.error("IG POST %s -> %s %s", path, r.status_code, r.text[:500])
    _check(r, path)
    return r.json()


async def me():
    return await _get("me", fields="user_id,username")


async def list_media(limit=25):
    data = await _get("me/media", fields="id,caption,media_type,media_url,permalink,timestamp", limit=limit)
    return data.get("data", [])


async def get_media(media_id: str):
    return await _get(media_id, fields="id,caption,media_type,media_url,permalink,timestamp")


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
    if config.DRY_RUN:
        return {"dry_run": True}
    return await _post(f"{comment_id}/replies", message=text)


async def private_reply(comment_id: str, text: str):
    """Komment yozgan odamga Direct'ga xabar (har bir kommentga 1 marta, 7 kun ichida)."""
    if config.DRY_RUN:
        return {"dry_run": True}
    res = await _post("me/messages", json_body={"recipient": {"comment_id": comment_id}, "message": {"text": text}})
    if res.get("message_id"):
        db.mark_sent(res["message_id"])
    return res


async def send_dm(igsid: str, text: str):
    if config.DRY_RUN:
        return {"dry_run": True}
    res = await _post("me/messages", json_body={"recipient": {"id": igsid}, "message": {"text": text}})
    if res.get("message_id"):
        db.mark_sent(res["message_id"])
    return res


async def refresh_token_if_needed():
    """Uzoq muddatli token 60 kun yashaydi. Har 7 kunda yangilaymiz."""
    last = db.kv_get("ig_token_refreshed", 0)
    if time.time() - last < 7 * 86400:
        return
    r = await _http.get(
        "https://graph.instagram.com/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": token()},
    )
    if r.status_code == 200 and r.json().get("access_token"):
        db.kv_set("ig_token", r.json()["access_token"])
        db.kv_set("ig_token_refreshed", time.time())
        log.info("Instagram token yangilandi")
    else:
        log.error("Token yangilanmadi: %s %s", r.status_code, r.text[:300])
        raise RuntimeError(f"Instagram token yangilanmadi: {r.status_code}")
