"""Mijozga xabar yetkazish. SMS kaliti (Eskiz.uz) bo'lsa avtomatik SMS, bo'lmasa egasiga tayyor matn."""
import logging
import os
import time

import httpx

from . import crm, db

log = logging.getLogger("yuborish")
ESKIZ = "https://notify.eskiz.uz/api"
ESKIZ_EMAIL = os.getenv("ESKIZ_EMAIL", "").strip()
ESKIZ_PASSWORD = os.getenv("ESKIZ_PASSWORD", "").strip()
ESKIZ_FROM = os.getenv("ESKIZ_FROM", "4546").strip()


def sms_bor() -> bool:
    return bool(ESKIZ_EMAIL and ESKIZ_PASSWORD)


async def _eskiz_token(http: httpx.AsyncClient, yangi=False) -> str:
    tok = db.kv_get("eskiz_token")
    if tok and not yangi and time.time() - db.kv_get("eskiz_token_ts", 0) < 20 * 86400:
        return tok
    r = await http.post(f"{ESKIZ}/auth/login", data={"email": ESKIZ_EMAIL, "password": ESKIZ_PASSWORD})
    r.raise_for_status()
    tok = r.json()["data"]["token"]
    db.kv_set("eskiz_token", tok)
    db.kv_set("eskiz_token_ts", time.time())
    return tok


async def sms(tel: str, text: str):
    async with httpx.AsyncClient(timeout=30) as http:
        for yangi in (False, True):
            tok = await _eskiz_token(http, yangi)
            r = await http.post(f"{ESKIZ}/message/sms/send", headers={"Authorization": f"Bearer {tok}"},
                                data={"mobile_phone": tel.lstrip("+"), "message": text, "from": ESKIZ_FROM})
            if r.status_code == 401 and not yangi:
                continue
            r.raise_for_status()
            return r.json()


async def mijozga(m: dict, text: str, sarlavha: str, send):
    """SMS yoqilgan bo'lsa yuboradi va egasiga xabar beradi; aks holda egasiga tayyor matn."""
    if sms_bor() and m.get("tel"):
        try:
            await sms(m["tel"], text)
            crm.touched(m["id"])
            await send(f"{sarlavha} — ✅ SMS yuborildi\n{crm.karta(m)}\n\n💬 {text}")
            return
        except Exception as e:
            log.exception("SMS xatosi: %s", e)
            await send(f"⚠️ SMS ketmadi ({e}). Qo'lda yuboring:")
    await send(f"{sarlavha} — 📤 shu mijozga yuboring\n{crm.karta(m)}\n\n💬 {text}",
               buttons=[[("✅ Yubordim", f"crm_ok:{m['id']}")]])
