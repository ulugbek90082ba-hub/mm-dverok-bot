"""Rom va plastik eshik uchun tovar rasxodi: shablon + razmer -> el, techka, zet, shtapik, oyna, furnitura.

O'lchamlar santimetrda. Profil me'yorlari (MEYOR) seriyaga bog'liq: standart qiymatlar taxminiy, egasi ilovadagi
"Me'yorlar" oynasida ustasining raqamlarini qo'yadi."""
import math

# katak: "" = ochilmaydigan (gluxoy), "o" = ochiladigan. shtulp: ikki qanot orasida techka yo'q
SHABLON = [
    {"k": "g1", "nomi": "Gluxoy", "katak": [""]},
    {"k": "o1", "nomi": "1 ta ochiladigan", "katak": ["o"]},
    {"k": "g2", "nomi": "2 ga bo'lingan gluxoy", "katak": ["", ""]},
    {"k": "o2", "nomi": "2 ga bo'lingan, 1 ochiladi", "katak": ["", "o"]},
    {"k": "oo2", "nomi": "2 ga bo'lingan, 2 ochiladi", "katak": ["o", "o"]},
    {"k": "o3", "nomi": "3 ga bo'lingan, o'rtasi ochiladi", "katak": ["", "o", ""]},
    {"k": "oo3", "nomi": "3 ga bo'lingan, 2 cheti ochiladi", "katak": ["o", "", "o"]},
    {"k": "oo4", "nomi": "4 ga bo'lingan, 2 ochiladi", "katak": ["", "o", "o", ""]},
    {"k": "f1", "nomi": "Framuga, 1 ochiladigan", "katak": ["o"], "ust": 1},
    {"k": "f2", "nomi": "Framuga, 2 ga bo'lingan, 1 ochiladi", "katak": ["", "o"], "ust": 1},
    {"k": "f3", "nomi": "Framuga, 3 ga bo'lingan, o'rtasi ochiladi", "katak": ["", "o", ""], "ust": 1},
    {"k": "s2", "nomi": "2 tabaqa, o'rtasida techkasiz", "katak": ["o", "o"], "shtulp": 1},
    {"k": "e1", "nomi": "Eshik, 1 tabaqa", "katak": ["o"], "eshik": 1},
    {"k": "e2", "nomi": "Eshik, 2 tabaqa", "katak": ["o", "o"], "eshik": 1, "shtulp": 1},
    {"k": "ef1", "nomi": "Eshik, framuga, 1 tabaqa", "katak": ["o"], "eshik": 1, "ust": 1},
    {"k": "ef2", "nomi": "Eshik, framuga, 2 tabaqa", "katak": ["o", "o"], "eshik": 1, "shtulp": 1, "ust": 1},
]
KALIT = {s["k"]: s for s in SHABLON}

# (kalit, nomi, standart qiymat, eng kam, eng ko'p)
MEYOR = [
    ("l_eni", "El (rama) ko'rinadigan eni", 4.3, 1, 15),
    ("t_eni", "Techka ko'rinadigan eni", 4.6, 1, 20),
    ("z_eni", "Zet ko'rinadigan eni (oynagacha)", 5.7, 1, 15),
    ("z_ust", "Zet rama ustiga chiqishi, har tomonga", 0.8, 0, 5),
    ("oyna", "Oyna profil ichiga kirishi, har tomonga", 1.2, 0, 5),
    ("payvand", "Payvand uchun qo'shimcha, har bo'lakka", 0.6, 0, 5),
    ("xlist", "Bitta profil uzunligi", 600, 200, 1000),
]
STANDART = {m[0]: m[2] for m in MEYOR}

# Bilimlar bazasidagi (kb.md) ochiladigan qanot chegaralari: seriya -> (deraza eni, bo'yi)
QANOT = {"Akfa 6500 Penta": (60, 120), "Engelberg": (90, 170)}


class Kichik(ValueError):
    """O'lcham tanlangan shablonga to'g'ri kelmaydi."""


def bolaklar(r: dict) -> list[float]:
    """Kataklar eni: yozilgan bo'lsa o'sha, bo'lmasa teng."""
    n = len(KALIT[r["shablon"]]["katak"])
    b = [float(x) for x in (r.get("bolinish") or "").split()]
    if not b:
        return [r["eni"] / n] * n
    if len(b) != n or min(b) <= 0 or abs(sum(b) - r["eni"]) > 0.11:
        raise Kichik(f"Bo'linishi {n} ta son bo'lsin, yig'indisi {r['eni']:g} sm chiqsin.")
    return b


def bitta(r: dict, m: dict) -> dict:
    """Bitta buyum: profil bo'laklari {nomi: [uzunlik, ...]}, oyna kv.m, furnitura."""
    s = KALIT[r["shablon"]]
    E, B, l, t, pay = r["eni"], r["boyi"], m["l_eni"], m["t_eni"], m["payvand"]
    eshik, shtulp = bool(s.get("eshik")), bool(s.get("shtulp"))
    past = 0 if eshik else l  # eshikning pastida el emas, porog
    P: dict[str, list[float]] = {}
    F: dict[str, float] = {}
    kes = lambda nomi, *uz: P.setdefault(nomi, []).extend(uz)
    dona = lambda nomi, n: F.__setitem__(nomi, F.get(nomi, 0) + n)
    oynalar, zet_per = [], 0.0

    kes("El (rama)", E + pay, B + pay, B + pay)
    kes("Porog", E) if eshik else kes("El (rama)", E + pay)
    pastki = B  # framugadan pastki qism bo'yi (yuqori chegarasi techka o'qi)
    ustki = l
    if s.get("ust"):
        fr = float(r.get("framuga") or 0)
        if not 15 <= fr <= B - 40:
            raise Kichik("Framuga bo'yini yozing (sm).")
        kes("Techka (impost)", E - 2 * l + pay)
        dona("Techka soyedinitel", 2)
        oynalar.append((E - 2 * l, fr - l - t / 2))
        pastki, ustki = B - fr, t / 2
    bosh = pastki - ustki - past  # yorug'lik bo'yi
    enlar = bolaklar(r)
    if not shtulp:
        for _ in enlar[1:]:
            kes("Techka (impost)", bosh + pay)
            dona("Techka soyedinitel", 2)
    else:
        kes("Shtulp", *[bosh + 2 * m["z_ust"]] * (len(enlar) - 1))
    for i, (e, k) in enumerate(zip(enlar, s["katak"])):
        orta = 0 if shtulp else t / 2
        w = e - (l if i == 0 else orta) - (l if i == len(enlar) - 1 else orta)
        if k != "o":
            oynalar.append((w, bosh))
            continue
        chet = 2 - ((i > 0) + (i < len(enlar) - 1) if shtulp else 0)  # shtulp tomonda ramaga chiqmaydi
        zw, zh = w + chet * m["z_ust"], bosh + (1 if eshik else 2) * m["z_ust"]
        kes("Zet (eshik)" if eshik else "Zet (stvorka)", zw + pay, zw + pay, zh + pay, zh + pay)
        zet_per += 2 * (zw + zh)
        oynalar.append((zw - 2 * m["z_eni"], zh - 2 * m["z_eni"]))
        dona("Petlya", 3 if eshik else 2)
        if not (shtulp and i > 0):
            dona("Ruchka", 1)
            dona("Eshik qulfi" if eshik else "Mexanizm" + (f" ({r['ochilish']})" if r.get("ochilish") else ""), 1)
    if min(min(o) for o in oynalar) < 5:
        raise Kichik("O'lcham bu shablonga kichik.")
    for w, h in oynalar:
        kes("Shtapik", w, w, h, h)
    oy = [(w + 2 * m["oyna"], h + 2 * m["oyna"]) for w, h in oynalar]
    rezina = 2 * zet_per + 2 * sum(2 * (w + h) for w, h in oynalar)
    setka = [(e, pastki) for e, k in zip(enlar, s["katak"]) if k == "o"] if r.get("setka") else []
    return {"profil": P, "dona": F, "oyna": oy, "rezina": rezina, "setka": setka}


def listlar(bolak: list[float], uzun: float) -> int:
    """Bo'laklarni uzun profillarga joylab, nechta butun profil kerakligini topadi (kattasidan boshlab)."""
    qoldiq: list[float] = []
    ortiq = 0
    for b in sorted(bolak, reverse=True):
        if b > uzun:  # bitta profildan chiqmaydi, ulanadi
            ortiq += math.ceil(b / uzun)
            continue
        for i, q in enumerate(qoldiq):
            if q >= b:
                qoldiq[i] = q - b - 0.4  # arra qalinligi
                break
        else:
            qoldiq.append(uzun - b - 0.4)
    return len(qoldiq) + ortiq


def ogoh(r: dict) -> str:
    """Qanot bazadagi chegaradan katta bo'lsa ogohlantiradi, lekin to'xtatmaydi."""
    s = KALIT.get(r.get("shablon") or "")
    if not s:
        return ""
    if s.get("eshik") and r["mahsulot"] == "Akfa 6500 Penta":
        return "Akfa 6500 eshikka tavsiya etilmaydi, 7000 Quatro oling."
    boy = r["boyi"] - (r.get("framuga") or 0 if s.get("ust") else 0)
    en = max((e for e, k in zip(bolaklar(r), s["katak"]) if k == "o"), default=0)
    if s.get("eshik") and r["mahsulot"] == "Akfa 7000 Quatro":
        chek = (85 if len(s["katak"]) == 1 else 80, 200)
    else:
        chek = QANOT.get(r["mahsulot"])
    if chek and en and (en > chek[0] or boy > chek[1]):
        return f"Ochiladigan qismi {en:g}×{boy:g} sm, {r['mahsulot']} uchun chegara {chek[0]}×{chek[1]} sm."
    return ""


def hisobla(razmerlar: list[dict], meyor: dict) -> list[dict]:
    """Buyurtmadagi hamma razmer bo'yicha jami rasxod qatorlari."""
    m = {**STANDART, **meyor}
    profil: dict[tuple, list[float]] = {}
    boshqa: dict[tuple, float] = {}
    qosh = lambda guruh, nomi, birlik, n: boshqa.__setitem__((guruh, nomi, birlik), boshqa.get((guruh, nomi, birlik), 0) + n)
    for r in razmerlar:
        n = r["soni"]
        if r.get("shablon") not in KALIT:
            qosh("Tayyor mahsulot", " ".join(x for x in (r["mahsulot"], r["rang"], f"{r['eni']:g}×{r['boyi']:g}") if x), "dona", n)
            continue
        x = bitta(r, m)
        tur = ", ".join(v for v in (r["mahsulot"], r["rang"]) if v)
        for nomi, uz in x["profil"].items():
            profil.setdefault((tur, nomi), []).extend(uz * n)
        for w, h in x["oyna"]:
            qosh("Oyna", f"{r['oyna'] or 'Oyna'} {round(w, 1):g}×{round(h, 1):g}", "dona", n)
            qosh("Oyna", f"Jami {r['oyna'] or 'oyna'}", "kv.m", w * h / 1e4 * n)
        qosh("Furnitura", "Rezina", "m", x["rezina"] / 100 * n)
        for nomi, k in x["dona"].items():
            qosh("Furnitura", nomi, "dona", k * n)
        for w, h in x["setka"]:
            qosh("Setka va podokonnik", f"{r['setka']}, {w:g}×{h:g}", "dona", n)
        if r["podokonnik"]:
            qosh("Setka va podokonnik", f"Podokonnik {r['podokonnik']}", "m", r["eni"] / 100 * n)
    out = []
    for (tur, nomi), uz in profil.items():
        soni: dict[float, int] = {}
        for u in uz:
            soni[round(u, 1)] = soni.get(round(u, 1), 0) + 1
        out.append({"guruh": tur, "nomi": nomi, "miqdor": round(sum(uz) / 100, 2), "birlik": "m",
                    "butun": listlar(uz, m["xlist"]), "kesim": sorted(soni.items(), reverse=True)})
    tartib = ["Oyna", "Furnitura", "Setka va podokonnik", "Tayyor mahsulot"]
    out += [{"guruh": g, "nomi": nomi, "miqdor": round(v, 2), "birlik": b}
            for (g, nomi, b), v in sorted(boshqa.items(), key=lambda z: (tartib.index(z[0][0]), not z[0][1].startswith("Jami")))]
    return out
