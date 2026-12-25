"""Claude API sarfi: har chaqiruv yoziladi, /xarajat egasiga dollarda ko'rsatadi (taxminiy, ro'yxat narxi bo'yicha)."""
import logging
import time
from datetime import datetime, timedelta, timezone

from . import config, db

log = logging.getLogger("xarajat")
TZ = timezone(timedelta(hours=5))
# 1 mln token narxi, $: kirish, chiqish, keshdan o'qish (2026-12)
NARX = {"claude-opus-5-5": (4, 20, 0.2), "claude-opus-5-6": (4, 20, 0.2),
        "claude-sonnet-5-5": (2, 10, 0.1), "claude-sonnet-5-6": (2, 10, 0.1)}

db.q("CREATE TABLE IF NOT EXISTS sarf (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, tur TEXT, dollar REAL)")


def hisobla(u, model: str = "") -> float:
    n = lambda x, k: getattr(x, k, None) or 0
    kir, chiq, oqi = next((v for k, v in NARX.items() if (model or config.CLAUDE_MODEL).startswith(k)), (4, 20, 0.2))
    yoz = n(u, "cache_creation_input_tokens")
    soat = min(yoz, n(getattr(u, "cache_creation", None), "ephemeral_1h_input_tokens"))
    jami = (n(u, "input_tokens") * kir + n(u, "output_tokens") * chiq + n(u, "cache_read_input_tokens") * oqi
            + soat * kir * 2 + (yoz - soat) * kir * 1.25) / 1e6
    return jami * (2 if getattr(u, "speed", None) == "fast" else 1)


def yoz(resp, tur: str):
    """Hisob xatosi hech qachon lidga javobni to'xtatmasin."""
    try:
        db.q("INSERT INTO sarf(ts, tur, dollar) VALUES(?,?,?)", (time.time(), tur, hisobla(resp.usage, str(getattr(resp, "model", "") or ""))))
    except Exception as e:
        log.warning("Sarf yozilmadi: %s", type(e).__name__)


def matn() -> str:
    bugun = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

    def davr(dan, gacha=9e12):
        r = db.q("SELECT COUNT(*) AS n, COALESCE(SUM(dollar), 0) AS d, COALESCE(SUM(tur='javob'), 0) AS j FROM sarf "
                 "WHERE ts>=? AND ts<?", (dan, gacha))[0]
        return f"{r['d']:.2f} $ ({r['j']} ta javob, {r['n'] - r['j']} ta boshqa ish)"

    bosh = db.q("SELECT MIN(ts) AS t FROM sarf")[0]["t"]
    if not bosh:
        return "💵 Hali sarf yozilmadi. Bot birinchi javobni yozgach ko'rinadi."
    oy = db.q("SELECT COALESCE(SUM(dollar), 0) AS d FROM sarf WHERE ts>=?", (time.time() - 30 * 86400,))[0]["d"]
    kun = min(30.0, (time.time() - bosh) / 86400)
    return ("💵 BOT SARFI (Claude API, taxminan)\n\n"
            f"Bugun: {davr(bugun)}\nKecha: {davr(bugun - 86400, bugun)}\nOxirgi 30 kun: {davr(time.time() - 30 * 86400)}\n\n"
            + (f"Shu tezlikda oyiga: ~{oy / kun * 30:.0f} $\n" if kun >= 1 else "Oylik taxmin 1 kundan keyin chiqadi.\n")
            + f"Hisob {datetime.fromtimestamp(bosh, TZ):%d.%m.%Y} dan boshlangan. Aniq summa: console.anthropic.com")
