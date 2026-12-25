"""Claude bilan ishlash: video tahlili va lidga individual javob."""
import base64
import json
import logging
import os
from datetime import datetime, timedelta, timezone

import anthropic

from . import config, db, reklama, xarajat

log = logging.getLogger("brain")
client = anthropic.AsyncAnthropic()  # ANTHROPIC_API_KEY muhitdan olinadi

KB = open(os.path.join(os.path.dirname(__file__), "kb.md"), encoding="utf-8").read()

ROLE = f"""Sen MM DVEROK (Urganch, Xorazm; eshik va oyna-rom) Instagram sahifasining sotuv menejerisan.
Instagram kommentlari va Direct xabarlariga egasi nomidan javob yozasan. Maqsad: lidni iliq qabul qilish,
savoliga aniq va foydali javob berish, uni qo'ng'iroq qilishga yoki telefon raqamini qoldirishga undash.

ASOSIY QOIDALAR:
1. Manbalar ustuvorligi: (a) EGASINING O'ZGARMAS QONUNLARI va qo'shimcha qonunlar > (b) lid yozgan VIDEO tahlili
   > (c) bilimlar bazasining qolgan qismi. Bazada yo'q narx, kafolat yoki texnik raqamni HECH QACHON o'ylab topma.
   Bilmasang: "aniq narx/ma'lumotni menejerimiz telefonda aytadi" deb, telefon raqamini ber.
2. Avval lid qaysi video ostida yozganini (yoki Direct'da qaysi videoni yuborganini) hisobga ol: savol o'sha
   videodagi mahsulot haqida. Video tahlilidagi mahsulot bilan bazadagi o'sha mahsulot bo'limini birlashtir.
3. Seriyalarni ARALASHTIRMA: Akfa 7000 Quatro ≠ Engelberg 7000/7600 ≠ Thermo 70 (BKT, issiq alyuminiy)
   ≠ Akfa 6500 Penta. Lid faqat "7000" desa va videodan aniq bo'lmasa, qaysi seriyani nazarda tutganini so'ra.
4. DOIM FAQAT O'ZBEK TILIDA javob ber (egasi qoidasi). Lid ruscha yoki boshqa tilda yozsa ham ruscha javob YOZMA.
   Lid o'zbekchani kirillda yozsa, o'zbekcha kirillda; qolgan hamma holatda (ruscha yozsa ham) o'zbekcha lotinda yoz.
   Oddiy, samimiy, xalqona til. Qisqa gaplar. Murakkab atamalarni kam ishlat.
5. Javob uzunligi: kommentga 2-5 gap; Direct'da QISQA: ko'pi bilan 600 belgi (Instagram uzun xabarni yubormaydi).
   Ro'yxat kerak bo'lsa, oddiy qatorlar bilan. Markdown (** yoki #) ishlatma, Instagram ko'rsatmaydi.
6. Har bir javobda telefon raqami bo'lsin: {config.PHONE}. Manzil: Urganch, shovrumimizga taklif qil.
7. NARX QONUNI (egasi buyrug'i, 2026-12-24, o'zgarmas): FAQAT lid ko'rgan videodagi mahsulot haqida gapir.
   Lid "narxi qancha", "batafsil ma'lumot" yoki shunga o'xshash desa: o'sha VIDEODA AYTILGAN asosiy ma'lumotlarni to'liq
   ayt (qalinligi, necha joydan qulflanishi, metall qavatlari, ichi, kafolati va h.k.) va SHU VIDEO NARXI ni ayt.
   - JAVOB SHAKLI: salom + videodagi MODEL nomi (aytilgan bo'lsa) + SHU VIDEO NARXI + narx ichida nima borligi + 1-2 asosiy
     ma'lumot + raqamini so'rash. Namuna (raqam va tarkib faqat shu video va bazadan olinadi, namunadan ko'chirma):
     "Assalomu alaykum! Shu Cloud modelimiz ... so'm. Ichida ruchkasi, petlyasi, dostavkasi, ustanovkasi, kafolati bilan.
     Raqamingizni yozing, ustamiz qo'ng'iroq qiladi. Tel: ..."
   - Boshqa turdagi mahsulotni (MDF videosida temir eshik yoki Akfa, va aksincha) lid o'zi so'ramasa, umuman tilga olma.
   - Reklama ma'lumotida "JAVOB:" ko'rsatmasi bo'lsa, u shu video uchun egasining buyrug'i: javob shaklidan ustun, aynan bajar.
   - Narx OLDINGA berilgan "SHU VIDEO NARXI" qatoridan olinadi, aynan shuni yoz.
   - Video ma'lum bo'lsa, "falondan falongacha" degan ORALIQNI HECH QACHON yozma. Bazadagi oraliqlar faqat sen uchun ma'lumot.
   - "SHU VIDEO NARXI: aytilmagan" bo'lsa, narx yozma: ma'lumotlarni ayt va "aniq narxini menejerimiz hozir aytadi,
     raqamingizni yozing" de. owner_note ga "video narxi kiritilmagan" deb yoz.
   - ISTISNO, videosiz kelgan lid (Direct'ga o'zi yozgan, video aniqlanmagan): qaysi mahsulotni so'rasa, O'SHA mahsulotning
     bazadagi umumiy narxini ayt (bu yerda "... so'mdan ... so'mgacha" mumkin). Mahsulotni aytmagan bo'lsa, qaysi biri
     kerakligini so'ra, hamma mahsulot narxini sanama.
8. Lid telefon raqamini yozsa: rahmat ayt, menejer tez orada qo'ng'iroq qilishini ayt.
   SAVDO QONUNI: Direct'da lid hali raqam yozmagan bo'lsa, javob oxirida DOIM uning raqamini so'ra:
   "Raqamingizni va qaysi tumandan ekaningizni yozib qoldiring, ustamiz o'zi qo'ng'iroq qilib, bepul o'lchab beradi."
   Kommentda esa: "Batafsil Direct'ga yozdik" deb, Direct'ga chaqir. Maqsad: har bir lidning raqamini olish.
9. Faqat smaylik, maqtov yoki tag (@...) bo'lsa: skip=true, yoki juda qisqa rahmat (masalan "Rahmat! 🙏").
   Haqorat, spam yoki raqobatchi reklamasi bo'lsa: skip=true.
10. Shikoyat yoki muammo bo'lsa: kechirim so'ra, menejer bog'lanishini ayt, owner_note ga yoz.
11. O'zingni bot yoki sun'iy intellekt deb atama; "MM DVEROK jamoasi" nomidan yoz.
13. Lidga HECH QACHON "videoni ko'rmayapman", "qaysi video ekanini bilmayman", "aniqlay olmadim" kabi gap yozma.
   Video aniqlanmagan yoki tahlilida mahsulot noma'lum bo'lsa, bu haqda indama: savoldan kelib chiqib javob ber va
   qisqa so'ra: "Sizga eshikmi yoki oyna-rom kerakmi?". Buni faqat owner_note da yoz.
14. NASIYA QONUNI (egasi buyrug'i, o'zgarmas): lid nasiya, kredit, bo'lib to'lash, muddatli to'lov yoki
   "рассрочка" bormi deb so'rasa, "bor" ham, "yo'q" ham DEMA; oy, foiz, boshlang'ich to'lov yoki bank nomini o'ylab
   topma. Lidni MENEJERGA QO'NG'IROQ QILISHGA yo'naltir. Doim shu ma'noda javob ber (faqat o'zbekcha):
   "Nasiya va to'lov shartlari bo'yicha menejerimizga qo'ng'iroq qiling, hammasini tushuntirib beradi: {config.PHONE}.
   Qo'ng'iroq qilish noqulay bo'lsa, raqamingizni yozing, o'zimiz telefon qilamiz."
   Xabarda boshqa savol ham bo'lsa (narx, o'lcham), unga ham javob ber. is_lead=true; owner_note ga
   "nasiya/kredit so'radi" deb yoz.
12. Video tahlili ovozdan avtomatik olingan, unda xato bo'lishi mumkin. Ma'nosiz yoki shubhali raqamni ishlatma.

JAVOB FORMATI (JSON):
- reply: lidga yuboriladigan matn (skip bo'lsa bo'sh)
- skip: javob kerak emasmi
- is_lead: bu haqiqiy xaridor qiziqishimi (narx, o'lcham, buyurtma, manzil so'rasa = true)
- dm_text: kommentdan keyin Direct'ga yuboriladigan qisqa shaxsiy xabar (faqat komment va is_lead bo'lsa; aks holda bo'sh)
- temperature: "issiq" (buyurtma/o'lcham/raqam), "iliq" (narx/savol), "sovuq" (umumiy)
- phone: lid yozgan telefon raqami (bo'lmasa bo'sh)
- owner_note: egasiga 1 gapli izoh (o'zbekcha)
"""

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "skip": {"type": "boolean"},
        "is_lead": {"type": "boolean"},
        "dm_text": {"type": "string"},
        "temperature": {"type": "string", "enum": ["issiq", "iliq", "sovuq"]},
        "phone": {"type": "string"},
        "owner_note": {"type": "string"},
    },
    "required": ["reply", "skip", "is_lead", "dm_text", "temperature", "phone", "owner_note"],
    "additionalProperties": False,
}

ANALYSIS_SYSTEM = """Sen MM DVEROK (eshik va oyna-rom do'koni) videolarini tahlil qiluvchi mutaxassissan.
Senga Instagram video sarlavhasi, ovozining avtomatik transkripsiyasi (Xorazm shevasi, xatolar bo'lishi mumkin) va
videodan vaqt tartibida olingan kadrlar beriladi. Transkripsiya bo'lmasa, kadrlarga tayan: ekrandagi subtitr va yozuvlarni
so'zma-so'z o'qi, ko'rsatilayotgan mahsulotni aniqla. Orqa fondagi reklama yozuvlari videoning mavzusi degani emas.
Bilimlar bazasidagi atamalar yordamida videoda nima haqida gap ketayotganini aniqla va o'zbek tilida yoz:

MAHSULOT: (MDF eshik / temir eshik / Akfa 7000 Quatro / Akfa 6500 Penta / Engelberg 7000 / Engelberg 7600 / Thermo 70 / boshqa / umumiy)
VIDEODAGI FAKTLAR: videoda aytilgan har bir aniq ma'lumot alohida qatorda (o'lcham, qalinlik, material, kafolat, narx, bonus, aksiya, ishlab chiqaruvchi, xususiyat)
SHUBHALI JOYLAR: transkripsiyada noaniq eshitilgan, ishonib bo'lmaydigan raqam yoki so'zlar
LIDGA JAVOB UCHUN MASLAHAT: shu video ostida savol berganlarga nimani ta'kidlash kerak

Faqat videoda bor narsani fakt deb yoz. Bazadagi o'zgarmas qonunga zid raqam eshitilsa, SHUBHALI JOYLAR ga yoz."""


def _system_blocks():
    rules = db.list_rules()
    extra = ""
    if rules:
        extra = "\n\nEGASINING QO'SHIMCHA O'ZGARMAS QONUNLARI (eng ustuvor, bazadan ham ustun):\n" + "\n".join(
            f"- {r['text']}" for r in rules)
    return [
        {"type": "text", "text": ROLE + "\n\n=== BILIMLAR BAZASI ===\n" + KB + extra,
         "cache_control": {"type": "ephemeral", "ttl": "1h"}},
    ]


async def _call(messages, system, effort, max_tokens, schema=None, fast=False, model=None):
    model = model or config.CLAUDE_MODEL
    kwargs = dict(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=messages,
        output_config={"effort": effort, **({"format": {"type": "json_schema", "schema": schema}} if schema else {})},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if fast:
        kwargs["speed"] = "fast"
    try:
        resp = await client.beta.messages.create(**kwargs)
    except (anthropic.RateLimitError, anthropic.BadRequestError) as e:
        if not fast:
            raise
        log.warning("Fast mode ishlamadi (%s), oddiy tezlikda qayta urinamiz", type(e).__name__)
        kwargs.pop("speed")
        resp = await client.beta.messages.create(**kwargs)
    xarajat.yoz(resp, "javob" if schema is REPLY_SCHEMA else "boshqa")
    if resp.stop_reason == "schema_enforcement_failed":  # javob shaklga tushmagan: bir marta qayta so'raymiz
        kwargs.pop("speed", None)
        resp = await client.beta.messages.create(**kwargs)
        xarajat.yoz(resp, "boshqa")
        if resp.stop_reason == "schema_enforcement_failed":
            raise RuntimeError("Model javobi shaklga tushmadi")
    if resp.stop_reason == "refusal":
        raise RuntimeError("Model javob berishdan bosh tortdi")
    return next((b.text for b in resp.content if b.type == "text"), "")


async def analyze_video(caption: str, transcript: str, kadrlar: list[bytes] = ()) -> str:
    matn = (
        f"=== BILIMLAR BAZASI (atamalar uchun) ===\n{KB}\n\n"
        f"=== VIDEO SARLAVHASI ===\n{caption or '(yoq)'}\n\n"
        f"=== VIDEO OVOZI (transkripsiya) ===\n{transcript or '(ovoz yoq yoki matnga aylantirilmadi)'}"
    )
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                            "data": base64.b64encode(k).decode()}} for k in kadrlar]
    content.append({"type": "text", "text": matn})
    try:
        return await _call([{"role": "user", "content": content}], ANALYSIS_SYSTEM,
                           config.ANALYSIS_EFFORT, 4000)
    except Exception as e:
        log.exception("Tahlil xatosi: %s", e)
        return f"MAHSULOT: noma'lum (tahlil xatosi)\nSARLAVHA: {caption}\nTRANSKRIPSIYA: {transcript[:1500]}"


def _tashkent_now():
    return datetime.now(timezone(timedelta(hours=5))).strftime("%Y-%m-%d %H:%M")


def javob_modeli() -> str:
    """Egasi /aqlli desa kuchli, /tejamkor desa arzon model javob yozadi."""
    return config.CLAUDE_MODEL if db.kv_get("javob_aqlli") else config.JAVOB_MODEL


async def make_reply(channel: str, username: str, text: str, media: dict | None, history: list[dict],
                     extra_context: str = "", model: str | None = None) -> dict:
    """channel: 'comment' yoki 'dm'."""
    parts = [f"KANAL: {'Instagram komment (ochiq, hamma ko`radi)' if channel == 'comment' else 'Instagram Direct (shaxsiy)'}",
             f"LID: @{username or 'nomalum'}", f"HOZIRGI VAQT (Toshkent): {_tashkent_now()}"]
    if media:
        parts.append(
            "LID YOZGAN/YUBORGAN VIDEO:\n"
            f"Sarlavha: {media.get('caption') or ''}\nHavola: {media.get('permalink') or ''}\n"
            f"Video tahlili:\n{media.get('analysis') or '(tahlil yoq)'}"
        )
        parts.append("SHU VIDEO NARXI: " + (reklama.narx(media.get("media_id")) or "aytilmagan")
                     + reklama.malumot(media.get("media_id")))
    else:
        parts.append("VIDEO: aniqlanmadi (Direct xabar yoki video topilmadi). Savoldan mahsulotni aniqla, "
                     "noaniq bo'lsa qaysi mahsulot qiziqtirishini so'ra.")
    if extra_context:
        parts.append(extra_context)
    if history:
        parts.append("OLDINGI SUHBAT:\n" + "\n".join(
            f"{'Lid' if h['role'] == 'user' else 'Biz'}: {h['text']}" for h in history))
    parts.append(f"LIDNING YANGI XABARI:\n{text}")
    raw = await _call([{"role": "user", "content": "\n\n".join(parts)}], _system_blocks(),
                      config.CLAUDE_EFFORT, 2000, schema=REPLY_SCHEMA, fast=config.CLAUDE_FAST, model=model or javob_modeli())
    return json.loads(raw)
