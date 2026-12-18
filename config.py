"""Tüm ayarlar .env dosyasından okunur."""
import os
from pathlib import Path

from dotenv import load_dotenv

KOK = Path(__file__).resolve().parent
load_dotenv(KOK / ".env")


def _bool(ad: str, varsayilan: bool) -> bool:
    deger = os.getenv(ad)
    if deger is None or deger.strip() == "":
        return varsayilan
    return deger.strip().lower() in ("1", "true", "evet", "yes", "on")


def _hesap_id(deger: str) -> str:
    deger = (deger or "").strip()
    if deger and not deger.startswith("act_"):
        deger = "act_" + deger
    return deger


DRY_RUN = _bool("DRY_RUN", True)

META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "").strip()
META_AD_ACCOUNT_ID = _hesap_id(os.getenv("META_AD_ACCOUNT_ID", ""))
META_PAGE_ID = os.getenv("META_PAGE_ID", "").strip()
META_INSTAGRAM_USER_ID = os.getenv("META_INSTAGRAM_USER_ID", "").strip()
META_API_VERSION = os.getenv("META_API_VERSION", "").strip() or None

HEDEF_ULKE = os.getenv("HEDEF_ULKE", "TR").strip().upper()

METIN_URETICI = os.getenv("METIN_URETICI", "claude").strip().lower()
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5").strip()

ISLETME_ADI = os.getenv("ISLETME_ADI", "İşletmem").strip()
ISLETME_TANIMI = os.getenv("ISLETME_TANIMI", "").strip()
MARKA_RENGI = os.getenv("MARKA_RENGI", "#E4572E").strip()
ISLETME_TELEFON = os.getenv("ISLETME_TELEFON", "").strip()
MARKA_KOYU = os.getenv("MARKA_KOYU", "#17191F").strip()
WEB_ADRESI = os.getenv("WEB_ADRESI", "").strip()
_logo = os.getenv("LOGO_DOSYASI", "").strip()
LOGO_DOSYASI = ((KOK / _logo) if not Path(_logo).is_absolute() else Path(_logo)) if _logo else None
ADRES = os.getenv("ADRES", "").strip()
ADRES_DETAY = os.getenv("ADRES_DETAY", "").strip()
WHATSAPP = os.getenv("WHATSAPP", "").strip()
# Günlük içerik: her gün paylaşılan reel ve gönderi ayrıca reklam olarak da çalıştırılır
GUNLUK_REKLAM_BUTCESI_TL = float(os.getenv("GUNLUK_REKLAM_BUTCESI_TL", "100") or 100)  # reklam başına, günlük
REKLAM_SURE_GUN = int(os.getenv("REKLAM_SURE_GUN", "3") or 3)  # her günün reklamı kaç gün yayında kalsın
GUNLUK_KLASORU = KOK / "gunluk"
KONUSMACI_ADI =os.getenv("KONUSMACI_ADI", "").strip()      # çekimli reel'de alt bant (isim)
KONUSMACI_UNVAN = os.getenv("KONUSMACI_UNVAN", "").strip()  # alt bant (unvan, kırmızı kutu)
PERSONEL_ULKELERI =[u.strip() for u in os.getenv("PERSONEL_ULKELERI", "").split(",") if u.strip()]
# Hizmet reklamlarının tasarımı: "tayga" (Instagram hesabındaki gönderi/reel tarzı) veya "kurumsal"
TASARIM_STILI = os.getenv("TASARIM_STILI", "tayga").strip().lower()
GUVEN_MADDELERI: list[tuple[str, str]] = [
    tuple(p.split("|", 1)) for p in os.getenv("GUVEN_MADDELERI", "").split(";") if "|" in p
]
# Reklam metinlerinde mutlaka uyulacak işletmeye özel kurallar (Claude'a iletilir)
ISLETME_NOTLARI = os.getenv("ISLETME_NOTLARI", "").strip()

_muzik = os.getenv("VIDEO_MUZIK", "").strip()
VIDEO_MUZIK = (KOK / _muzik) if _muzik and not Path(_muzik).is_absolute() else (Path(_muzik) if _muzik else None)

URUNLER_CSV = KOK / "urunler.csv"
TASLAK_KLASORU = KOK / "taslaklar"
TASLAK_KLASORU.mkdir(exist_ok=True)


def meta_eksikler() -> list[str]:
    """Gerçek yayın için eksik Meta ayarlarını döndürür."""
    eksik = []
    if not META_ACCESS_TOKEN:
        eksik.append("META_ACCESS_TOKEN")
    if not META_AD_ACCOUNT_ID:
        eksik.append("META_AD_ACCOUNT_ID")
    if not META_PAGE_ID:
        eksik.append("META_PAGE_ID")
    return eksik
