"""Reklama postlari. Meta reklamaga videoning alohida nusxasini qo'yadi: nusxani asl videoga bog'laymiz."""
import json
import os

from . import db

ROYXAT = json.load(open(os.path.join(os.path.dirname(__file__), "reklama.json"), encoding="utf-8"))


def top(media_id=None, ad_id=None, url: str = "") -> dict | None:
    for r in ROYXAT:
        if ((media_id and str(media_id) == r["nusxa"]) or (ad_id and str(ad_id) in r["ads"])
                or (url and r["kod"] in url)):
            return r
    return None


def bizniki(media_id) -> bool:
    """Ro'yxatdagi reklama posti yoki uning nusxasi."""
    return any(str(media_id) in (r["post"], r["nusxa"]) for r in ROYXAT)


def narx(post) -> str:
    """Egasi shu video uchun aytgan narx (Telegram /narx ustun), bo'lmasa bo'sh."""
    r = next((r for r in ROYXAT if r["post"] == str(post)), None)
    return db.kv_get(f"video_narx:{post}") or (r or {}).get("narx") or ""


def malumot(post) -> str:
    """Egasi shu video uchun aytgan ma'lumot va javob ko'rsatmasi (lid reklamadan kelmagan bo'lsa ham)."""
    r = next((r for r in ROYXAT if r["post"] == str(post)), None)
    return f"\nSHU VIDEO MA'LUMOTI (egasi aytgan): {r['matn']}" if r and r.get("matn") else ""


def asl(media_id):
    """Reklama nusxasi bo'lsa asl post raqami, bo'lmasa o'zi."""
    if not media_id:
        return media_id
    r = top(media_id=media_id)
    return r["post"] if r else (db.kv_get("reklama_nusxa") or {}).get(str(media_id)) or str(media_id)


def nusxalar() -> dict[str, str]:
    """Tekshiriladigan reklama postlari: raqami -> nomi (ro'yxatdagilar + webhook orqali o'rganilganlar)."""
    out = {m: "yangi reklama" for m in (db.kv_get("reklama_nusxa") or {})}
    out.update({r["nusxa"]: r["nomi"] for r in ROYXAT})
    return out


def organ(media: dict):
    """Webhook'dagi media: ro'yxatda yo'q reklama posti bo'lsa eslab qolamiz."""
    mid, asli = str(media.get("id") or ""), str(media.get("original_media_id") or "")
    if not mid or top(media_id=mid) or not (media.get("ad_id") or media.get("media_product_type") == "AD"):
        return
    bor = db.kv_get("reklama_nusxa") or {}
    if mid not in bor or (asli and bor[mid] != asli):
        bor[mid] = asli or mid
        db.kv_set("reklama_nusxa", bor)


def izoh(r: dict | None) -> str:
    if not r:
        return ""
    return (f"LID REKLAMADAN KELDI: «{r['nomi']}»."
            + (f"\nReklamada yozilgan matn (lid shuni o'qigan, narx va shartlar shunga zid bo'lmasin): {r['matn']}"
               if r.get("matn") else ""))
