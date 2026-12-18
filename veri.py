"""Ürün listesi (CSV) ve reklam taslaklarının (JSON) okunup yazılması."""
import csv
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import config


@dataclass
class Urun:
    kod: str
    urun_adi: str
    aciklama: str
    fiyat: str
    eski_fiyat: str
    gorsel: str
    link: str
    gunluk_butce_tl: float
    yas_min: int
    yas_max: int
    # İsteğe bağlı sütunlar
    dil: str = "tr"            # reklam metninin dili: tr / en / ru
    konum: str = ""            # "enlem,boylam,yarıçap_km" (boşsa tüm ülke)
    ozel_kategori: str = ""    # Meta özel reklam kategorisi: EMPLOYMENT, HOUSING, FINANCIAL_PRODUCTS_SERVICES...
    cekim: str = ""            # (hizmet) kendi çektiğiniz dikey video; reel bunun üstüne kurulur

    @property
    def cekim_yolu(self) -> Path | None:
        if not self.cekim:
            return None
        yol = Path(self.cekim)
        if not yol.is_absolute():
            yol = config.KOK / yol
        return yol if yol.exists() else None

    @property
    def gorsel_yollari(self) -> list[Path]:
        """'gorsel' sütunu birden fazla fotoğraf alabilir: a.jpg;b.jpg (videoda sırayla gösterilir)."""
        yollar = []
        for parca in self.gorsel.split(";"):
            parca = parca.strip()
            if not parca:
                continue
            yol = Path(parca)
            if not yol.is_absolute():
                yol = config.KOK / yol
            if yol.exists():
                yollar.append(yol)
        return yollar

    @property
    def gorsel_yolu(self) -> Path | None:
        yollar = self.gorsel_yollari
        return yollar[0] if yollar else None


def urunleri_oku() -> list[Urun]:
    if not config.URUNLER_CSV.exists():
        return []
    urunler = []
    with open(config.URUNLER_CSV, encoding="utf-8-sig", newline="") as f:
        for satir in csv.DictReader(f):
            if not (satir.get("kod") or "").strip():
                continue
            urunler.append(
                Urun(
                    kod=satir["kod"].strip(),
                    urun_adi=(satir.get("urun_adi") or "").strip(),
                    aciklama=(satir.get("aciklama") or "").strip(),
                    fiyat=(satir.get("fiyat") or "").strip(),
                    eski_fiyat=(satir.get("eski_fiyat") or "").strip(),
                    gorsel=(satir.get("gorsel") or "").strip(),
                    link=(satir.get("link") or "").strip(),
                    gunluk_butce_tl=float(satir.get("gunluk_butce_tl") or 100),
                    yas_min=int(satir.get("yas_min") or 18),
                    yas_max=int(satir.get("yas_max") or 65),
                    dil=(satir.get("dil") or "tr").strip().lower(),
                    konum=(satir.get("konum") or "").strip(),
                    ozel_kategori=(satir.get("ozel_kategori") or "").strip().upper(),
                    cekim=(satir.get("cekim") or "").strip(),
                )
            )
    return urunler


def urun_bul(kod: str) -> Urun | None:
    return next((u for u in urunleri_oku() if u.kod == kod), None)


# ---------------- Taslaklar ----------------
# Her taslak: taslaklar/<taslak_id>/taslak.json + gorsel.jpg
# durum: "taslak" -> "meta_hazir" (Meta'da DURAKLATILMIŞ) -> "yayinda" <-> "durduruldu"


def _taslak_dosyasi(taslak_id: str) -> Path:
    return config.TASLAK_KLASORU / taslak_id / "taslak.json"


def yeni_taslak_id(urun_kodu: str) -> str:
    return f"{urun_kodu}_{datetime.now():%Y%m%d_%H%M%S}"


def taslak_kaydet(taslak: dict) -> None:
    yol = _taslak_dosyasi(taslak["id"])
    yol.parent.mkdir(parents=True, exist_ok=True)
    taslak["guncellendi"] = datetime.now().isoformat(timespec="seconds")
    yol.write_text(json.dumps(taslak, ensure_ascii=False, indent=2), encoding="utf-8")


def taslak_oku(taslak_id: str) -> dict | None:
    yol = _taslak_dosyasi(taslak_id)
    if not yol.exists():
        return None
    return json.loads(yol.read_text(encoding="utf-8"))


def taslaklari_listele() -> list[dict]:
    taslaklar = []
    for yol in config.TASLAK_KLASORU.glob("*/taslak.json"):
        try:
            taslaklar.append(json.loads(yol.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(taslaklar, key=lambda t: t.get("olusturuldu", ""), reverse=True)


def gorsel_yolu(taslak_id: str) -> Path:
    return config.TASLAK_KLASORU / taslak_id / "gorsel.jpg"


def video_yolu(taslak_id: str) -> Path:
    return config.TASLAK_KLASORU / taslak_id / "video.mp4"


def kapak_yolu(taslak_id: str) -> Path:
    """Video reklamın küçük resmi (Meta video reklamlarda zorunlu)."""
    return config.TASLAK_KLASORU / taslak_id / "kapak.jpg"
