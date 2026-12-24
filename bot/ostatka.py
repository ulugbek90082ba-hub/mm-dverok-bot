"""Ombor qoldig'i: NJ Doors "ostatka sklad" kanali postlaridan qaysi model, qaysi o'lcham borligi.

Manba: kanalning o'zi (bot admin bo'lsa, yangi va tahrirlangan postlar) yoki egasi botga forward qilgan postlar.
Soni va ulgurji narxi faqat egasiga ko'rinadi, mijozga va Claude'ga berilmaydi.
"""
import json
import re
import time

from . import db

db.q("CREATE TABLE IF NOT EXISTS ostatka (kod TEXT PRIMARY KEY, nomi TEXT, olcham TEXT, manba TEXT, ts REAL)")
MUDDAT = {"kanal": 7 * 86400, "forward": 86400}  # shundan eski qoldiqqa ishonmaymiz
QATOR = re.compile(r"^\W*(\d{3})\W*?\)?\s*[-–—:=]+\s*(\d{0,4})\s*(?:sht|шт|ta|dona)?\W*$", re.I)
OYNASIZ = re.compile(r"\b(?:gluxoy|gluhoy|gluxaya|glukhoy|глухой|глухая|oynasiz|shishasiz)\b", re.I)
OYNALI = re.compile(r"\b(?:steklo|stiklo|steklom|so steklom|стекло|стеклом|oynali|oyna|shishali|ostekl\w*|остекл\w*)\b", re.I)
KIRILL = str.maketrans("АВЕКМНОРСТХавекмнорстх", "ABEKMHOPCTXabekmhopctx")


def _kod(s: str) -> str:
    return re.sub(r"[^a-z0-9а-яё]", "", s.translate(KIRILL).lower())


def oqi(text: str) -> tuple[str, dict] | None:
    """Post matni -> (nomi, {eni sm: soni}). Ostatka posti bo'lmasa None."""
    qator = [q.strip() for q in (text or "").split("\n") if q.strip()]
    olcham = {}
    for q in qator[1:]:
        m = QATOR.match(q)
        if m and 300 <= int(m.group(1)) <= 1200:
            olcham[str(int(m.group(1)) // 10)] = int(m.group(2) or 0)
    if len(olcham) < 2 or not re.search(r"[^\W\d_]", qator[0]):
        return None
    return qator[0][:80], olcham


def saqla(nomi: str, olcham: dict, manba: str) -> str:
    kod = _kod(nomi)
    db.q("INSERT INTO ostatka(kod, nomi, olcham, manba, ts) VALUES(?,?,?,?,?) ON CONFLICT(kod) DO UPDATE SET "
         "nomi=excluded.nomi, olcham=excluded.olcham, manba=excluded.manba, ts=excluded.ts",
         (kod, nomi, json.dumps(olcham), manba, time.time()))
    return kod


def _boshi(nomi: str, model: str) -> str | None:
    """Post nomi shu model kodi bilan boshlansa, qolgan qismi ("GREY GLUXOY"), bo'lmasa None."""
    harf = [h for h in _kod(model)]
    i = 0
    for n, h in enumerate(nomi.translate(KIRILL).lower()):
        if i == len(harf):
            return None if h.isalnum() and h.isdigit() == harf[-1].isdigit() else nomi[n:]
        if h == harf[i]:
            i += 1
        elif h.isalnum():
            return None
    return "" if i == len(harf) else None


def bog(nomi: str, modellar: list[dict]) -> tuple[str, list[dict]]:
    """Post qaysi katalog modeliniki: ("m2", []). Rangi aniq mos kelmasa ("", nomzodlar): egasidan so'raladi."""
    aytgan = db.kv_get(f"ostatka_bog:{_kod(nomi)}")
    if aytgan:
        return aytgan, []
    nomzod = []
    for m in modellar:
        qoldi = _boshi(nomi, m["nomi"])
        if qoldi is None:
            continue
        rang = re.findall(r"\w+", OYNALI.sub(" ", OYNASIZ.sub(" ", qoldi)).lower())
        bor = set(re.findall(r"\w+", (m["nomi"] + " " + (m["izoh"] or "")).lower()))
        if rang and all(r in bor for r in rang):
            return f"m{m['id']}", []
        nomzod.append(m)
    return "", nomzod


def _turi(nomi: str) -> str:
    return "oynasiz" if OYNASIZ.search(nomi) else "oynali" if OYNALI.search(nomi) else ""


def _yangimi(r) -> bool:
    return time.time() - r["ts"] < MUDDAT.get(r["manba"], 0)


def bori(kalit: str, modellar: list[dict]) -> str:
    """Mijozga: "oynasiz 60, 70, 80 sm; oynali 80 sm". Yangi ma'lumot yo'q yoki qolmagan bo'lsa bo'sh."""
    out: dict = {}
    m = next((x for x in modellar if f"m{x['id']}" == kalit), None)
    for r in db.q("SELECT * FROM ostatka ORDER BY nomi"):
        if _yangimi(r) and bog(r["nomi"], modellar)[0] == kalit:
            eni = [int(e) for e, n in json.loads(r["olcham"]).items() if n > 0]
            if eni:
                nom = _turi(r["nomi"])
                if m and "ranglari" in (m["izoh"] or "").lower():  # bir necha rangli model: qaysi rangi borligi ham aytiladi
                    qoldi = _boshi(r["nomi"], m["nomi"])
                    rang = OYNALI.sub(" ", OYNASIZ.sub(" ", r["nomi"] if qoldi is None else qoldi))
                    nom = " ".join(re.findall(r"\w+", rang) + [nom]).lower().strip()
                out.setdefault(nom, set()).update(eni)
    return "; ".join(f"{t} {', '.join(map(str, sorted(e)))} sm".strip() for t, e in sorted(out.items(), reverse=True))


def royxat(modellar: list[dict]) -> str:
    """Egasiga: soni bilan to'liq ro'yxat, katalogdagilari birinchi."""
    ichida, boshqa = [], []
    nomlar = {f"m{m['id']}": m["nomi"] for m in modellar}
    for r in db.q("SELECT * FROM ostatka ORDER BY nomi"):
        bor = ", ".join(f"{e}→{n}" for e, n in sorted(json.loads(r["olcham"]).items(), key=lambda x: int(x[0])) if n) or "qolmagan"
        k = bog(r["nomi"], modellar)[0]
        vaqt = time.strftime("%d.%m %H:%M", time.gmtime(r["ts"] + 5 * 3600)) + ("" if _yangimi(r) else " ⚠️ eskirgan")
        (ichida if k in nomlar else boshqa).append(f"• {r['nomi']}: {bor} ({vaqt})")
    if not ichida and not boshqa:
        return "📦 Ostatka hali yo'q. Kanaldagi postlarni shu yerga forward qiling."
    return ("📦 OSTATKA (faqat sizga)\n\nKatalogda bor:\n" + ("\n".join(ichida) or "• hali yo'q")
            + (f"\n\nKatalogga qo'shilmagan ({len(boshqa)} ta):\n" + "\n".join(boshqa) if boshqa else ""))
