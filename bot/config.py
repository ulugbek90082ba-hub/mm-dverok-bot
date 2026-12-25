"""Sozlamalar: hammasi muhit o'zgaruvchilaridan (environment variables) olinadi."""
import os


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# Instagram (Instagram Login API, graph.instagram.com)
IG_ACCESS_TOKEN = _env("IG_ACCESS_TOKEN")
IG_APP_SECRET = _env("IG_APP_SECRET").strip()
IG_APP_ID = _env("IG_APP_ID", "1903739577708797")
PUBLIC_URL = _env("RENDER_EXTERNAL_URL", "https://mm-dverok-bot.onrender.com").rstrip("/")
IG_API_VERSION = _env("IG_API_VERSION", "v23.0")
IG_GRAPH = f"https://graph.instagram.com/{IG_API_VERSION}"
WEBHOOK_VERIFY_TOKEN = _env("WEBHOOK_VERIFY_TOKEN", "mmdverok-verify")

# Claude
CLAUDE_MODEL = _env("CLAUDE_MODEL", "claude-opus-5-5")
JAVOB_MODEL = _env("JAVOB_MODEL", "claude-sonnet-5-6")  # lidga javob: 2 barobar arzon; video tahlili CLAUDE_MODEL da qoladi
CLAUDE_EFFORT = _env("CLAUDE_EFFORT", "low")          # javob tezligi uchun
CLAUDE_FAST = _env("CLAUDE_FAST", "0") == "1"          # fast mode: tezroq, lekin 2x narx; egasi tejashni tanladi
ANALYSIS_EFFORT = _env("ANALYSIS_EFFORT", "high")      # video tahlili uchun

# Videoni matnga aylantirish (OpenAI transcription API)
OPENAI_API_KEY = _env("OPENAI_API_KEY")
TRANSCRIBE_MODEL = _env("TRANSCRIBE_MODEL", "whisper-1")

# Egasiga hisobot (Telegram)
def _tg_token(raw: str) -> str:
    # Telefonda nusxalanganda token ichiga qator tashlanishi yoki ortiqcha matn tushishi mumkin
    import re
    m = re.search(r"\d{6,}:[A-Za-z0-9_-]{30,}", re.sub(r"\s+", "", raw))
    return m.group(0) if m else re.sub(r"\s+", "", raw)


TELEGRAM_BOT_TOKEN = _tg_token(_env("TELEGRAM_BOT_TOKEN"))
TELEGRAM_CHAT_ID = _env("TELEGRAM_CHAT_ID")
MIJOZ_BOT_TOKEN = _tg_token(_env("MIJOZ_BOT_TOKEN"))  # mijozlar uchun alohida katalog bot

ILOVA_BOT_TOKEN = _tg_token(_env("ILOVA_BOT_TOKEN"))  # jamoa ilovasi uchun alohida bot (bo'lmasa lidlar boti ishlatiladi)

# Boshqa
DB_PATH = _env("DB_PATH", "/data/bot.db")
DRY_RUN = _env("DRY_RUN", "0") == "1"                  # 1 = Instagramga yubormaydi, faqat hisobot
PRIVATE_REPLY = _env("PRIVATE_REPLY", "1") == "1"      # kommentga qo'shimcha Direct xabar
MEDIA_POLL_SECONDS = int(_env("MEDIA_POLL_SECONDS", "120"))
OWNER_TAKEOVER_HOURS = int(_env("OWNER_TAKEOVER_HOURS", "12"))
PHONE = _env("BUSINESS_PHONE", "+998 33 005 66 66")
