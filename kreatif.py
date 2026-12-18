"""Reklam kreatifi üretimi: metin (Claude veya şablon) + 1080x1080 reklam görseli."""
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field

import config
import veri

CTA_SECENEKLERI = ["SHOP_NOW", "ORDER_NOW", "LEARN_MORE", "BUY_NOW", "GET_OFFER", "CONTACT_US"]
CTA_ETIKET = {
    "SHOP_NOW": "Alışverişe Başla",
    "ORDER_NOW": "Hemen Sipariş Ver",
    "LEARN_MORE": "Daha Fazla Bilgi",
    "BUY_NOW": "Hemen Satın Al",
    "GET_OFFER": "Teklifi Al",
    "CONTACT_US": "Bize Ulaşın",
}
# Videonun kapanış kartındaki buton yazısı için diller (Meta kendi butonunu zaten yerelleştirir)
CTA_ETIKET_DIL = {
    "tr": CTA_ETIKET,
    "en": {"SHOP_NOW": "Shop Now", "ORDER_NOW": "Order Now", "LEARN_MORE": "Learn More",
           "BUY_NOW": "Buy Now", "GET_OFFER": "Get Offer", "CONTACT_US": "Contact Us"},
    "ru": {"SHOP_NOW": "Купить", "ORDER_NOW": "Заказать", "LEARN_MORE": "Подробнее",
           "BUY_NOW": "Купить сейчас", "GET_OFFER": "Получить предложение", "CONTACT_US": "Связаться с нами"},
}
DIL_ADI = {"tr": "Türkçe", "en": "İngilizce", "ru": "Rusça"}

# Meta'nın önerdiği/kestiği uzunluklar (+ video alanları)
SINIR = {"ana_metin": 300, "baslik": 40, "aciklama": 30, "gorsel_yazi": 32, "kanca": 60, "madde": 40}


class ReklamMetni(BaseModel):
    ana_metin: str = Field(description="Reklamın üstündeki ana metin. İlk cümle dikkat çekici, en fazla 3 kısa cümle, 1-2 emoji olabilir.")
    baslik: str = Field(description="Görselin altındaki başlık, en fazla 40 karakter.")
    aciklama: str = Field(description="Başlığın altındaki kısa açıklama, en fazla 30 karakter.")
    gorsel_yazi: str = Field(description="Görselin üzerine basılacak 2-5 kelimelik slogan.")
    cta: Literal["SHOP_NOW", "ORDER_NOW", "LEARN_MORE", "BUY_NOW", "GET_OFFER", "CONTACT_US"]
    kanca: str = Field(default="", description="Videonun ilk 3 saniyesinde çıkacak, izleyiciyi durduran kısa soru veya cümle (en fazla 8 kelime).")
    maddeler: list[str] = Field(default_factory=list, description="Hizmetin 3 somut faydası; her biri en fazla 5 kelime.")


def _kisalt(metin: str, sinir: int) -> str:
    metin = " ".join(metin.split())
    return metin if len(metin) <= sinir else metin[: sinir - 1].rstrip() + "…"


def _sinirla(m: ReklamMetni) -> ReklamMetni:
    return ReklamMetni(
        ana_metin=_kisalt(m.ana_metin, SINIR["ana_metin"]),
        baslik=_kisalt(m.baslik, SINIR["baslik"]),
        aciklama=_kisalt(m.aciklama, SINIR["aciklama"]),
        gorsel_yazi=_kisalt(m.gorsel_yazi, SINIR["gorsel_yazi"]),
        cta=m.cta,
        kanca=_kisalt(m.kanca, SINIR["kanca"]),
        maddeler=[_kisalt(x, SINIR["madde"]) for x in m.maddeler if x.strip()][:3],
    )


# ---------------- Metin üretimi ----------------

def _sablon_metin(urun: veri.Urun) -> ReklamMetni:
    if not urun.fiyat:  # hizmet reklamı (fiyatsız)
        ilk_cumle = urun.aciklama.split(".")[0]
        parcalar = [p.strip() for p in ilk_cumle.replace(";", ",").split(",") if p.strip()]
        return ReklamMetni(
            ana_metin=f"{urun.urun_adi} ✨ {urun.aciklama}",
            baslik=urun.urun_adi,
            aciklama=config.ISLETME_ADI,
            gorsel_yazi=urun.urun_adi,
            cta="LEARN_MORE",
            kanca=f"{urun.urun_adi} mı arıyorsunuz?",
            maddeler=[p[:1].upper() + p[1:] for p in parcalar[:3]],
        )
    indirim = f" {urun.eski_fiyat} TL yerine sadece {urun.fiyat} TL!" if urun.eski_fiyat else f" Sadece {urun.fiyat} TL."
    return ReklamMetni(
        ana_metin=f"{urun.urun_adi} ile tanışın ✨ {urun.aciklama}{indirim}",
        baslik=urun.urun_adi,
        aciklama=f"{urun.fiyat} TL",
        gorsel_yazi="İndirimi Kaçırmayın!" if urun.eski_fiyat else "Şimdi Keşfedin",
        cta="SHOP_NOW",
    )


def _claude_metin(urun: veri.Urun, ek_talimat: str = "") -> ReklamMetni:
    import anthropic

    client = anthropic.Anthropic()
    sistem = (
        f"Sen {config.ISLETME_ADI} için Facebook ve Instagram reklam metinleri yazan bir metin yazarısın. "
        f"İşletme: {config.ISLETME_TANIMI or config.ISLETME_ADI}. "
        "Samimi ve ikna edici yaz. Abartılı, yanıltıcı veya doğrulanamayan iddialarda bulunma "
        "(\"en iyi\", \"garantili sonuç\", \"kesin onay\", sağlık vaadi gibi). Meta reklam politikalarına uy; "
        "kişinin özelliklerini ima eden ifadeler (\"Kilolu musun?\", \"Yabancı mısın?\" gibi) kullanma. "
        "Fiyat bilgisini yalnızca verilen değerlerle kullan; fiyat verilmemişse fiyat yazma."
    )
    if config.ISLETME_NOTLARI:
        sistem += f" İşletmeye özel kurallar: {config.ISLETME_NOTLARI}"
    fiyat = (f"{urun.fiyat} TL" + (f" (önceki fiyat {urun.eski_fiyat} TL)" if urun.eski_fiyat else "")) if urun.fiyat else "yok (hizmet)"
    istem = (
        f"Ürün/hizmet: {urun.urun_adi}\nAçıklama: {urun.aciklama}\nFiyat: {fiyat}\n"
        f"Hedef kitle yaşı: {urun.yas_min}-{urun.yas_max}\n"
        f"Reklam dili: {DIL_ADI.get(urun.dil, 'Türkçe')} (tüm alanları bu dilde yaz)\n\n"
        "Bunun için tek bir reklam metni yaz. Video için 'kanca' (ilk 3 saniyede izleyiciyi durduran kısa cümle) "
        "ve tam 3 'madde' (somut fayda, her biri en fazla 5 kelime) de yaz."
    )
    if ek_talimat:
        istem += f"\nEk istek: {ek_talimat}"

    yanit = client.beta.messages.parse(
        model=config.CLAUDE_MODEL,
        max_tokens=16000,
        output_config={"effort": "low"},
        # Model isteği geri çevirirse sunucu tarafında uygun bir modelle yeniden dener
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=sistem,
        messages=[{"role": "user", "content": istem}],
        output_format=ReklamMetni,
    )
    if yanit.stop_reason == "refusal" or yanit.parsed_output is None:
        raise RuntimeError("Claude bu ürün için metin üretmedi; açıklamayı gözden geçirip tekrar deneyin.")
    return yanit.parsed_output


def metin_uret(urun: veri.Urun, ek_talimat: str = "") -> ReklamMetni:
    if config.METIN_URETICI == "claude":
        metin = _claude_metin(urun, ek_talimat)
    else:
        metin = _sablon_metin(urun)
    return _sinirla(metin)


# ---------------- Görsel üretimi ----------------

_FONT_ADAYLARI = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _font(boyut: int) -> ImageFont.FreeTypeFont:
    for yol in _FONT_ADAYLARI:
        if Path(yol).exists():
            return ImageFont.truetype(yol, boyut)
    return ImageFont.load_default(size=boyut)


def _renk(hex_renk: str) -> tuple[int, int, int]:
    h = hex_renk.lstrip("#")
    try:
        return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (228, 87, 46)


def _sigdir(ciz: ImageDraw.ImageDraw, metin: str, max_gen: int, max_yuk: int, baslangic: int):
    """Metni verilen kutuya sığacak en büyük font boyutuyla satırlara böler."""
    for boyut in range(baslangic, 20, -4):
        font = _font(boyut)
        karakter = max(8, int(max_gen / (boyut * 0.55)))
        satirlar = textwrap.wrap(metin, width=karakter) or [metin]
        genislik = max(ciz.textlength(s, font=font) for s in satirlar)
        yukseklik = len(satirlar) * boyut * 1.2
        if genislik <= max_gen and yukseklik <= max_yuk:
            return font, satirlar, boyut
    font = _font(22)
    return font, textwrap.wrap(metin, width=60), 22


def gorsel_uret(urun: veri.Urun, metin: ReklamMetni, hedef: Path) -> Path:
    if not urun.fiyat and config.TASARIM_STILI == "tayga":  # hizmet: Tayga Instagram gönderi tarzı (4:5)
        import tayga_stil

        return tayga_stil.gonderi(urun.urun_adi, metin, hedef, urun.dil, urun.gorsel_yolu)
    if not urun.fiyat:  # hizmet reklamı: kurumsal kare tasarım
        import hizmet_gorsel

        return hizmet_gorsel.kare_gorsel(urun.urun_adi, metin, hedef, urun.dil)
    W = 1080
    BAND = 250
    marka = _renk(config.MARKA_RENGI)
    tuval = Image.new("RGB", (W, W), (250, 248, 245))
    ciz = ImageDraw.Draw(tuval)

    # Ürün fotoğrafı (yoksa ürün adıyla sade bir zemin)
    foto_alani = (W - 100, W - BAND - 80)
    if urun.gorsel_yolu:
        foto = ImageOps.exif_transpose(Image.open(urun.gorsel_yolu)).convert("RGB")
        foto = ImageOps.contain(foto, foto_alani, Image.LANCZOS)
        tuval.paste(foto, ((W - foto.width) // 2, 40 + (foto_alani[1] - foto.height) // 2))
    else:
        font, satirlar, boyut = _sigdir(ciz, urun.urun_adi, W - 200, foto_alani[1] - 100, 110)
        y = 40 + (foto_alani[1] - len(satirlar) * boyut * 1.2) / 2
        for s in satirlar:
            ciz.text((W / 2, y), s, font=font, fill=marka, anchor="mt")
            y += boyut * 1.2

    # Alt marka bandı + slogan
    ciz.rectangle([0, W - BAND, W, W], fill=marka)
    font, satirlar, boyut = _sigdir(ciz, metin.gorsel_yazi, W - 120, BAND - 90, 84)
    y = W - BAND + (BAND - 50 - len(satirlar) * boyut * 1.2) / 2
    for s in satirlar:
        ciz.text((W / 2, y), s, font=font, fill="white", anchor="mt")
        y += boyut * 1.2
    alt = config.ISLETME_ADI + (f"  •  {config.ISLETME_TELEFON}" if config.ISLETME_TELEFON else "")
    ciz.text((W / 2, W - 30), alt, font=_font(30), fill=(255, 255, 255), anchor="ms")

    # Fiyat rozeti
    if urun.fiyat:
        r = 120
        cx, cy = W - r - 30, r + 30
        ciz.ellipse([cx - r, cy - r, cx + r, cy + r], fill=marka, outline="white", width=6)
        if urun.eski_fiyat:
            fnt = _font(34)
            eski = f"{urun.eski_fiyat} TL"
            ciz.text((cx, cy - 40), eski, font=fnt, fill=(255, 235, 225), anchor="mm")
            g = ciz.textlength(eski, font=fnt)
            ciz.line([cx - g / 2, cy - 40, cx + g / 2, cy - 40], fill="white", width=4)
            ciz.text((cx, cy + 20), f"{urun.fiyat} TL", font=_font(56), fill="white", anchor="mm")
        else:
            ciz.text((cx, cy), f"{urun.fiyat} TL", font=_font(56), fill="white", anchor="mm")

    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.save(hedef, "JPEG", quality=92)
    return hedef


# ---------------- Taslak oluşturma ----------------

def taslak_olustur(urun: veri.Urun, ek_talimat: str = "", hazir_metin: ReklamMetni | None = None) -> dict:
    metin = _sinirla(hazir_metin) if hazir_metin else metin_uret(urun, ek_talimat)
    taslak_id = veri.yeni_taslak_id(urun.kod)
    gorsel_uret(urun, metin, veri.gorsel_yolu(taslak_id))
    taslak = {
        "id": taslak_id,
        "urun_kodu": urun.kod,
        "urun_adi": urun.urun_adi,
        "link": urun.link,
        "gunluk_butce_tl": urun.gunluk_butce_tl,
        "yas_min": urun.yas_min,
        "yas_max": urun.yas_max,
        "dil": urun.dil,
        "konum": urun.konum,
        "ozel_kategori": urun.ozel_kategori,
        "metin": metin.model_dump(),
        "metin_kaynagi": "hazir" if hazir_metin else config.METIN_URETICI,
        "format": "gorsel",  # "gorsel" veya "video"
        "durum": "taslak",
        "meta": {},
        "olusturuldu": datetime.now().isoformat(timespec="seconds"),
    }
    veri.taslak_kaydet(taslak)
    return taslak


def taslak_gorselini_yenile(taslak: dict) -> None:
    """Slogan değiştirildiğinde görseli yeniden çizer."""
    urun = veri.urun_bul(taslak["urun_kodu"])
    if urun is None:
        return
    gorsel_uret(urun, ReklamMetni(**taslak["metin"]), veri.gorsel_yolu(taslak["id"]))
