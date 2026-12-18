"""Dikey (9:16) reklam videosu üretimi — Reels / Stories / Akış için.

Akış (12 sn):
  0.0 – 8.5 sn : ürün fotoğrafları yavaş yakınlaşarak (birden fazlaysa geçişli) gösterilir
  0.6 sn       : slogan bandı kayarak girer
  3.0 sn       : fiyat rozeti "zıplayarak" belirir
  8.0 – 12 sn  : marka renginde kapanış kartı: ürün adı, fiyat, nabız gibi atan buton

Kareler Pillow ile çizilir, imageio-ffmpeg (içinde hazır ffmpeg var) ile H.264 MP4'e yazılır.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

import config
import veri
from kreatif import CTA_ETIKET_DIL, ReklamMetni, _font, _renk, _sigdir

W, H = 1080, 1920
FPS = 30
SURE = 12.0
KAPANIS = 8.0          # kapanış kartının başladığı an
FOTO_BOYUT = 1000      # ekrandaki fotoğraf karesi
FOTO_Y = 300
ZEMIN = (250, 248, 245)


# ---------------- yardımcılar ----------------

def _sinirla(x: float) -> float:
    return max(0.0, min(1.0, x))


def _yumusak(x: float) -> float:  # ease-out cubic
    x = _sinirla(x)
    return 1 - (1 - x) ** 3


def _ziplama(x: float) -> float:  # ease-out-back (hafif taşma)
    x = _sinirla(x)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _yapistir(tuval: Image.Image, katman: Image.Image, xy: tuple[int, int], saydamlik: float = 1.0) -> None:
    if saydamlik <= 0:
        return
    if saydamlik < 1:
        katman = katman.copy()
        katman.putalpha(katman.getchannel("A").point(lambda v: int(v * saydamlik)))
    tuval.paste(katman, xy, katman)


def _yazi_bloku(ciz: ImageDraw.ImageDraw, metin: str, kutu: tuple[int, int, int, int], renk, baslangic: int) -> None:
    x0, y0, x1, y1 = kutu
    font, satirlar, boyut = _sigdir(ciz, metin, x1 - x0, y1 - y0, baslangic)
    y = y0 + ((y1 - y0) - len(satirlar) * boyut * 1.2) / 2
    for s in satirlar:
        ciz.text(((x0 + x1) / 2, y), s, font=font, fill=renk, anchor="mt")
        y += boyut * 1.2


# ---------------- sabit katmanlar (bir kez çizilir) ----------------

class _Katmanlar:
    def __init__(self, urun: veri.Urun, metin: ReklamMetni):
        self.marka = _renk(config.MARKA_RENGI)
        self.urun = urun
        self.metin = metin

        # Ken Burns için fotoğrafları biraz büyük kare olarak hazırla
        kaynak = 1240
        self.fotolar: list[Image.Image] = []
        for yol in urun.gorsel_yollari[:4]:
            img = ImageOps.exif_transpose(Image.open(yol)).convert("RGB")
            # fotoğrafı bulanık bir zeminin üstüne sığdır (kırpma yok)
            zemin = ImageOps.fit(img, (kaynak, kaynak), Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
            zemin = Image.blend(zemin, Image.new("RGB", zemin.size, ZEMIN), 0.45)
            on = ImageOps.contain(img, (kaynak - 80, kaynak - 80), Image.LANCZOS)
            zemin.paste(on, ((kaynak - on.width) // 2, (kaynak - on.height) // 2))
            self.fotolar.append(zemin)
        if not self.fotolar:  # fotoğraf yoksa ürün adıyla sade bir kare
            img = Image.new("RGB", (kaynak, kaynak), (255, 255, 255))
            _yazi_bloku(ImageDraw.Draw(img), urun.urun_adi, (120, 120, kaynak - 120, kaynak - 120), self.marka, 150)
            self.fotolar.append(img)

        # Üst başlık: işletme adı
        self.ust = Image.new("RGBA", (W, 160), (0, 0, 0, 0))
        ImageDraw.Draw(self.ust).text((W / 2, 110), config.ISLETME_ADI, font=_font(54), fill=self.marka + (255,), anchor="ms")

        # Slogan bandı
        self.slogan = Image.new("RGBA", (W - 80, 300), (0, 0, 0, 0))
        c = ImageDraw.Draw(self.slogan)
        c.rounded_rectangle([0, 0, W - 81, 299], 36, fill=self.marka + (255,))
        _yazi_bloku(c, metin.gorsel_yazi, (50, 30, W - 130, 270), (255, 255, 255), 96)

        # Fiyat rozeti
        self.rozet = None
        if urun.fiyat:
            r = 150
            self.rozet = Image.new("RGBA", (2 * r + 12, 2 * r + 12), (0, 0, 0, 0))
            c = ImageDraw.Draw(self.rozet)
            c.ellipse([6, 6, 2 * r + 6, 2 * r + 6], fill=self.marka + (255,), outline=(255, 255, 255, 255), width=8)
            m = r + 6
            if urun.eski_fiyat:
                fnt = _font(42)
                eski = f"{urun.eski_fiyat} TL"
                c.text((m, m - 50), eski, font=fnt, fill=(255, 235, 225, 255), anchor="mm")
                g = c.textlength(eski, font=fnt)
                c.line([m - g / 2, m - 50, m + g / 2, m - 50], fill=(255, 255, 255, 255), width=5)
                c.text((m, m + 25), f"{urun.fiyat} TL", font=_font(70), fill=(255, 255, 255, 255), anchor="mm")
            else:
                c.text((m, m), f"{urun.fiyat} TL", font=_font(70), fill=(255, 255, 255, 255), anchor="mm")

        # Kapanış kartı
        self.kapanis = Image.new("RGB", (W, H), self.marka)
        c = ImageDraw.Draw(self.kapanis)
        kucuk = self.fotolar[0].resize((520, 520), Image.LANCZOS)
        maske = Image.new("L", kucuk.size, 0)
        ImageDraw.Draw(maske).rounded_rectangle([0, 0, 519, 519], 48, fill=255)
        self.kapanis.paste(kucuk, ((W - 520) // 2, 260), maske)
        _yazi_bloku(c, urun.urun_adi, (80, 830, W - 80, 1080), (255, 255, 255), 100)
        if urun.fiyat:
            fiyat_y = 1150
            if urun.eski_fiyat:
                fnt = _font(54)
                eski = f"{urun.eski_fiyat} TL"
                c.text((W / 2, fiyat_y), eski, font=fnt, fill=(255, 225, 215), anchor="mm")
                g = c.textlength(eski, font=fnt)
                c.line([W / 2 - g / 2, fiyat_y, W / 2 + g / 2, fiyat_y], fill=(255, 255, 255), width=6)
                fiyat_y += 90
            c.text((W / 2, fiyat_y), f"{urun.fiyat} TL", font=_font(120), fill=(255, 255, 255), anchor="mm")
        else:
            # Fiyatsız (hizmet) reklam: fiyat yerine slogan
            _yazi_bloku(c, metin.gorsel_yazi, (100, 1110, W - 100, 1330), (255, 240, 232), 64)
        if config.ISLETME_TELEFON:
            c.text((W / 2, 1650), config.ISLETME_TELEFON, font=_font(60), fill=(255, 255, 255), anchor="mm")
        c.text((W / 2, H - 120), config.ISLETME_ADI, font=_font(46), fill=(255, 255, 255), anchor="ms")

        # Buton (nabız efekti için ayrı katman)
        etiketler = CTA_ETIKET_DIL.get(urun.dil, CTA_ETIKET_DIL["tr"])
        etiket = etiketler.get(metin.cta, "Hemen Keşfet")
        fnt = _font(64)
        gen = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(etiket, font=fnt)) + 140
        self.buton = Image.new("RGBA", (gen, 150), (0, 0, 0, 0))
        c = ImageDraw.Draw(self.buton)
        c.rounded_rectangle([0, 0, gen - 1, 149], 75, fill=(255, 255, 255, 255))
        c.text((gen / 2, 75), etiket, font=fnt, fill=self.marka + (255,), anchor="mm")


# ---------------- kare çizimi ----------------

def _foto_karesi(k: _Katmanlar, t: float) -> Image.Image:
    n = len(k.fotolar)
    bolum = (KAPANIS + 0.5) / n
    gecis = 0.5

    def kadraj(i: int, yerel: float) -> Image.Image:
        p = _sinirla(yerel / bolum)
        img = k.fotolar[i]
        boyut = int(img.width - 200 * p)  # yavaş yakınlaşma
        x = (img.width - boyut) // 2
        y = (img.height - boyut) // 2
        return img.crop((x, y, x + boyut, y + boyut)).resize((FOTO_BOYUT, FOTO_BOYUT), Image.BILINEAR)

    i = min(int(t // bolum), n - 1)
    yerel = t - i * bolum
    kare = kadraj(i, yerel)
    if i + 1 < n and yerel > bolum - gecis:
        a = (yerel - (bolum - gecis)) / gecis
        kare = Image.blend(kare, kadraj(i + 1, yerel - bolum), _yumusak(a))
    return kare


_FOTO_MASKE = None


def _kare(k: _Katmanlar, t: float) -> Image.Image:
    global _FOTO_MASKE
    if _FOTO_MASKE is None:
        _FOTO_MASKE = Image.new("L", (FOTO_BOYUT, FOTO_BOYUT), 0)
        ImageDraw.Draw(_FOTO_MASKE).rounded_rectangle([0, 0, FOTO_BOYUT - 1, FOTO_BOYUT - 1], 48, fill=255)

    tuval = Image.new("RGB", (W, H), ZEMIN)

    if t < KAPANIS + 0.6:
        # üst başlık
        _yapistir(tuval, k.ust, (0, 40), _yumusak(t / 0.5))

        # fotoğraf: aşağıdan kayarak girer
        giris = _yumusak(t / 0.7)
        foto = _foto_karesi(k, t).convert("RGBA")
        foto.putalpha(_FOTO_MASKE.point(lambda v: int(v * giris)))
        tuval.paste(foto, ((W - FOTO_BOYUT) // 2, FOTO_Y + int(80 * (1 - giris))), foto)

        # slogan bandı: soldan kayar
        s = _yumusak((t - 0.6) / 0.7)
        if s > 0:
            x = 40 - int((1 - s) * 400)
            _yapistir(tuval, k.slogan, (x, FOTO_Y + FOTO_BOYUT + 60), s)

        # fiyat rozeti: zıplayarak büyür
        if k.rozet is not None:
            p = (t - 3.0) / 0.5
            if p > 0:
                olcek = max(0.01, _ziplama(p))
                rz = k.rozet.resize((max(1, int(k.rozet.width * olcek)),) * 2, Image.BILINEAR)
                cx, cy = W - 210, FOTO_Y + 40
                _yapistir(tuval, rz, (cx - rz.width // 2, cy - rz.height // 2))

    # kapanış kartı
    if t >= KAPANIS:
        a = _yumusak((t - KAPANIS) / 0.5)
        tuval = Image.blend(tuval, k.kapanis, a) if a < 1 else k.kapanis.copy()
        olcek = 1 + 0.06 * math.sin((t - KAPANIS) * 2 * math.pi * 1.2)
        b = k.buton.resize((int(k.buton.width * olcek), int(k.buton.height * olcek)), Image.BILINEAR)
        _yapistir(tuval, b, ((W - b.width) // 2, 1480 - b.height // 2), a)

    return tuval


# ---------------- dışa açık fonksiyonlar ----------------

def video_uret(urun: veri.Urun, metin: ReklamMetni, hedef: Path, kapak: Path | None = None) -> Path:
    if not urun.fiyat and config.TASARIM_STILI == "tayga":  # hizmet: Tayga reel tarzı
        import tayga_stil

        personel = "personel" in urun.urun_adi.lower()
        return tayga_stil.reel_uret(urun.urun_adi, metin, hedef, kapak, urun.dil, urun.cekim_yolu, personel)
    if not urun.fiyat:  # hizmet reklamı: kurumsal, sahneli şablon
        import hizmet_video

        return hizmet_video.video_uret(urun.urun_adi, metin, hedef, kapak, urun.dil)

    import imageio_ffmpeg

    k = _Katmanlar(urun, metin)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(".tmp.mp4")

    muzik = config.VIDEO_MUZIK if config.VIDEO_MUZIK and config.VIDEO_MUZIK.exists() else None
    cikis = ["-movflags", "+faststart", "-t", f"{SURE}"]
    if muzik:
        cikis += ["-af", f"afade=t=in:d=0.5,afade=t=out:st={SURE - 1.5}:d=1.5"]

    yazici = imageio_ffmpeg.write_frames(
        str(gecici),
        (W, H),
        fps=FPS,
        quality=8,
        macro_block_size=8,
        output_params=cikis,
        audio_path=str(muzik) if muzik else None,
        audio_codec="aac" if muzik else None,
    )
    yazici.send(None)
    try:
        for i in range(int(SURE * FPS)):
            yazici.send(np.asarray(_kare(k, i / FPS)).tobytes())
    finally:
        yazici.close()
    gecici.replace(hedef)

    if kapak is not None:
        _kare(k, 4.5).save(kapak, "JPEG", quality=90)
    return hedef


def taslak_videosu_uret(taslak: dict) -> Path:
    urun = veri.urun_bul(taslak["urun_kodu"])
    if urun is None:
        raise ValueError("Ürün urunler.csv içinde bulunamadı.")
    return video_uret(
        urun,
        ReklamMetni(**taslak["metin"]),
        veri.video_yolu(taslak["id"]),
        veri.kapak_yolu(taslak["id"]),
    )
