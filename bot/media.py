"""Yangi videolarni topish, ovozini matnga aylantirish va tahlil qilish."""
import asyncio
import logging
import os
import subprocess
import tempfile

import json

import httpx

from . import brain, config, db, ig, telegram

log = logging.getLogger("media")
_locks: dict[str, asyncio.Lock] = {}
_SEED_PATH = os.path.join(os.path.dirname(__file__), "seed_transcripts.json")
SEED = json.load(open(_SEED_PATH, encoding="utf-8")) if os.path.exists(_SEED_PATH) else {}

UZ_PROMPT = (
    "MM DVEROK, Urganch, Xorazm. Eshik, oyna-rom, Akfa 7000 Quatro, Akfa 6500 Penta, Engelberg 7000, "
    "Engelberg 7600, Thermo 70, issiq alyuminiy, poliamid, MDF eshik, shpon, ekoshpon, temir eshik, "
    "kafolat, kalyonniy oyna, steklopaket, dvoynoy mexanizm, moskitniy setka, kvadrat metr, so'm."
)


async def transcribe(video: bytes) -> str:
    if not config.OPENAI_API_KEY:
        return ""
    with tempfile.TemporaryDirectory() as d:
        src, dst = os.path.join(d, "v.mp4"), os.path.join(d, "a.mp3")
        with open(src, "wb") as f:
            f.write(video)
        proc = await asyncio.to_thread(
            subprocess.run,
            ["ffmpeg", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", dst],
            capture_output=True,
        )
        if proc.returncode != 0 or not os.path.exists(dst):
            log.warning("ffmpeg ishlamadi, videoning o'zini yuboramiz")
            dst = src
        with open(dst, "rb") as f:
            audio = f.read()
    async with httpx.AsyncClient(timeout=300) as http:
        r = await http.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
            data={"model": config.TRANSCRIBE_MODEL, "language": "uz", "prompt": UZ_PROMPT},
            files={"file": (os.path.basename(dst), audio)},
        )
        r.raise_for_status()
        return r.json().get("text", "")


def _kadrlar(video: bytes, soni: int = 10) -> list[bytes]:
    """Videodan bir tekis oraliqda kadrlar (jpeg)."""
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "v")
        with open(src, "wb") as f:
            f.write(video)
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                           capture_output=True, text=True, timeout=60)
        try:
            uzunlik = max(float(p.stdout.strip()), 0.5)
        except ValueError:
            uzunlik = 1.0  # rasm
        out = []
        for i in range(soni if uzunlik > 1 else 1):
            dst = os.path.join(d, f"{i}.jpg")
            subprocess.run(["ffmpeg", "-y", "-ss", f"{uzunlik * (i + 0.5) / soni:.2f}" if uzunlik > 1 else "0", "-i", src,
                            "-frames:v", "1", "-vf", "scale='min(720,iw)':-2", "-q:v", "4", dst],
                           capture_output=True, timeout=60)
            if os.path.exists(dst) and os.path.getsize(dst):
                with open(dst, "rb") as f:
                    out.append(f.read())
        return out


def _korilmagan(row: dict) -> bool:
    """Ovoz matni ham yo'q, kadrlari ham ko'rilmagan video: bot mazmunini bilmaydi."""
    yangi_matn = bool(SEED.get(row["media_id"]))  # ovoz matni keyin qo'shilgan bo'lsa, qayta tahlil
    return (not row.get("transcript") and (yangi_matn or not db.kv_get(f"kadr:{row['media_id']}"))
            and (db.kv_get(f"kadr_urinish:{row['media_id']}") or 0) < 3)


async def ensure_analyzed(media_id: str, notify=True) -> dict | None:
    """Video tahlil qilinmagan bo'lsa, hozir tahlil qiladi. Tahlilni qaytaradi."""
    lock = _locks.setdefault(media_id, asyncio.Lock())
    async with lock:
        row = db.get_media(media_id)
        if row and row.get("status") == "done" and not _korilmagan(row):
            return row
        qayta = bool(row and row.get("status") == "done")
        db.kv_set(f"kadr_urinish:{media_id}", (db.kv_get(f"kadr_urinish:{media_id}") or 0) + 1)
        try:
            m = await ig.get_media(media_id)
        except Exception as e:
            log.error("Media olinmadi %s: %s", media_id, e)
            return row
        caption = m.get("caption") or ""
        transcript = SEED.get(media_id, "")  # oldindan sifatli matnga aylantirilgan videolar
        kadrlar = []
        if not transcript:
            for url in (m.get("media_url"), m.get("thumbnail_url")):
                if not url or kadrlar:
                    continue
                try:
                    fayl = await ig.download(url)
                    kadrlar = await asyncio.to_thread(_kadrlar, fayl)
                except Exception as e:
                    log.error("Kadr olinmadi %s: %s", media_id, type(e).__name__)
                    continue
                if m.get("media_type") == "VIDEO" and url == m.get("media_url"):
                    try:
                        transcript = await transcribe(fayl)
                    except Exception as e:
                        log.error("Transkripsiya xatosi %s: %s", media_id, e)
        analysis = await brain.analyze_video(caption, transcript, kadrlar)
        if "(tahlil xatosi)" in analysis:
            if qayta:
                return row  # eski tahlil saqlanib qolsin
        elif kadrlar:
            db.kv_set(f"kadr:{media_id}", True)
        db.upsert_media(
            media_id, media_type=m.get("media_type"), caption=caption, permalink=m.get("permalink"),
            timestamp=m.get("timestamp"), transcript=transcript, analysis=analysis, status="done",
        )
        if notify and not qayta:
            await telegram.send(
                "🎬 Yangi video tahlil qilindi\n"
                f"{m.get('permalink', '')}\n\n{analysis[:3000]}\n\n"
                "Xato bo'lsa, /qonun buyrug'i bilan to'g'rilang.",
                buttons=[[("📣 Doimiy mijozlarga yuborish", f"igpush:{media_id}")]],
            )
            await telegram.narx_sora(db.get_media(media_id))
        return db.get_media(media_id)


async def poll_new_media_forever():
    first_run = db.kv_get("media_initialized") is None
    while True:
        try:
            await ig.refresh_token_if_needed()
        except Exception as e:
            await telegram.send(f"⚠️ Instagram tokenini yangilab bo'lmadi: {e}")
        try:
            for m in await ig.list_media(limit=12 if first_run else 5):
                if not db.get_media(m["id"]) or db.get_media(m["id"]).get("status") != "done":
                    await ensure_analyzed(m["id"], notify=not first_run)
            for row in db.recent_media(100):
                if _korilmagan(row):
                    await ensure_analyzed(row["media_id"], notify=False)
            if first_run:
                db.kv_set("media_initialized", True)
                first_run = False
        except Exception as e:
            log.exception("Media tekshiruvi xatosi: %s", e)
        await asyncio.sleep(config.MEDIA_POLL_SECONDS)
