"""Görsel ve videoların ortak tasarım dili: renkler, fontlar, logo, ikonlar, metin yerleşimi.

Kenar yumuşatma için şekiller 3 kat büyük çizilip küçültülür (süper örnekleme).
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config

SS = 3  # süper örnekleme katsayısı

_FONTLAR = {
    "black": ["C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/arialbd.ttf"],
    "bold": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
    "semi": ["C:/Windows/Fonts/seguisb.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
    "regular": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"],
    "sym": ["C:/Windows/Fonts/seguisym.ttf"],
}
_YEDEK = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]


@lru_cache(maxsize=256)
def font(agirlik: str, boyut: int) -> ImageFont.FreeTypeFont:
    for yol in _FONTLAR.get(agirlik, []) + _YEDEK:
        if Path(yol).exists():
            return ImageFont.truetype(yol, boyut)
    return ImageFont.load_default(size=boyut)


def renk(hex_renk: str, varsayilan=(218, 37, 29)) -> tuple[int, int, int]:
    h = hex_renk.lstrip("#")
    try:
        return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return varsayilan


def karistir(a, b, t: float):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


VURGU = renk(config.MARKA_RENGI)
KOYU = renk(config.MARKA_KOYU, (23, 25, 31))
KOYU_2 = karistir(KOYU, (255, 255, 255), 0.10)
BEYAZ = (255, 255, 255)
GRI = (150, 153, 160)
METIN_KOYU = (28, 30, 36)


# ---------------- zemin ----------------

def gradyan(gen: int, yuk: int, ust, alt, aci_derece: float = 90) -> Image.Image:
    """Doğrusal gradyan (90 = yukarıdan aşağı)."""
    a = math.radians(aci_derece)
    y, x = np.mgrid[0:yuk, 0:gen].astype(np.float32)
    t = (x * math.cos(a) + y * math.sin(a))
    t = (t - t.min()) / max(1e-6, (t.max() - t.min()))
    ust = np.array(ust, np.float32)
    alt = np.array(alt, np.float32)
    dizi = ust[None, None, :] * (1 - t[..., None]) + alt[None, None, :] * t[..., None]
    return Image.fromarray(dizi.astype(np.uint8), "RGB")


def isik(cap: int, renk_, guc: float = 0.5) -> Image.Image:
    """Yumuşak, yuvarlak renkli ışık lekesi (RGBA)."""
    y, x = np.mgrid[0:cap, 0:cap].astype(np.float32)
    r = np.sqrt((x - cap / 2) ** 2 + (y - cap / 2) ** 2) / (cap / 2)
    alfa = np.clip(1 - r, 0, 1) ** 2.2 * 255 * guc
    dizi = np.zeros((cap, cap, 4), np.uint8)
    dizi[..., :3] = renk_
    dizi[..., 3] = alfa.astype(np.uint8)
    return Image.fromarray(dizi, "RGBA")


def yelpaze(gen: int, yuk: int, merkez: tuple[float, float], renk_, cizgi: int = 26, aralik: float = 4.2,
            baslangic: float = -95, kalinlik: int = 5, saydamlik: int = 70) -> Image.Image:
    """Logodaki kırmızı yelpazeyi anımsatan, bir noktadan açılan ince çizgiler (RGBA)."""
    buyuk = Image.new("RGBA", (gen * 2, yuk * 2), (0, 0, 0, 0))
    c = ImageDraw.Draw(buyuk)
    mx, my = merkez[0] * 2, merkez[1] * 2
    uzunluk = (gen + yuk) * 4
    for i in range(cizgi):
        aci = math.radians(baslangic + i * aralik)
        x2, y2 = mx + math.cos(aci) * uzunluk, my + math.sin(aci) * uzunluk
        a = int(saydamlik * (0.35 + 0.65 * (i / max(1, cizgi - 1))))
        c.line([mx, my, x2, y2], fill=renk_ + (a,), width=kalinlik * 2)
    return buyuk.resize((gen, yuk), Image.LANCZOS)


# ---------------- şekiller ----------------

def yuvarlak_kutu(gen: int, yuk: int, yaricap: int, dolgu, kenar=None, kenar_kalinlik: int = 0) -> Image.Image:
    b = Image.new("RGBA", (gen * SS, yuk * SS), (0, 0, 0, 0))
    c = ImageDraw.Draw(b)
    c.rounded_rectangle([0, 0, gen * SS - 1, yuk * SS - 1], yaricap * SS, fill=dolgu,
                        outline=kenar, width=kenar_kalinlik * SS)
    return b.resize((gen, yuk), Image.LANCZOS)


def golge(katman: Image.Image, bulaniklik: int = 30, saydamlik: float = 0.35, kayma: tuple[int, int] = (0, 14)) -> tuple[Image.Image, tuple[int, int]]:
    """Katmanın yumuşak gölgesini döndürür: (gölge, katmana göre konum farkı)."""
    pay = bulaniklik * 2
    g = Image.new("RGBA", (katman.width + 2 * pay, katman.height + 2 * pay), (0, 0, 0, 0))
    siyah = Image.new("RGBA", katman.size, (0, 0, 0, 255))
    g.paste(siyah, (pay, pay), katman.getchannel("A").point(lambda v: int(v * saydamlik)))
    g = g.filter(ImageFilter.GaussianBlur(bulaniklik))
    return g, (kayma[0] - pay, kayma[1] - pay)


def onay_ikonu(cap: int, zemin=None, isaret=BEYAZ) -> Image.Image:
    zemin = zemin or VURGU
    b = Image.new("RGBA", (cap * SS, cap * SS), (0, 0, 0, 0))
    c = ImageDraw.Draw(b)
    c.ellipse([0, 0, cap * SS - 1, cap * SS - 1], fill=zemin + (255,))
    s = cap * SS
    c.line([(s * 0.28, s * 0.53), (s * 0.44, s * 0.68), (s * 0.73, s * 0.36)], fill=isaret + (255,),
           width=int(s * 0.1), joint="curve")
    return b.resize((cap, cap), Image.LANCZOS)


def telefon_ikonu(cap: int, zemin=None, isaret=BEYAZ) -> Image.Image:
    """Renkli daire içinde ahize sembolü (Segoe UI Symbol ☎)."""
    zemin = zemin or VURGU
    s = cap * SS
    b = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    c = ImageDraw.Draw(b)
    c.ellipse([0, 0, s - 1, s - 1], fill=zemin + (255,))
    sembol = font("sym", int(s * 0.58))
    c.text((s / 2, s / 2 + s * 0.02), "☎", font=sembol, fill=isaret + (255,), anchor="mm")
    return b.resize((cap, cap), Image.LANCZOS)


# ---------------- logo ----------------

@lru_cache(maxsize=16)
def logo(genislik: int) -> Image.Image | None:
    yol = config.LOGO_DOSYASI
    if not yol or not Path(yol).exists():
        return None
    img = Image.open(yol).convert("RGBA")
    bbox = img.getchannel("A").getbbox()
    if bbox:
        img = img.crop(bbox)
    oran = genislik / img.width
    return img.resize((genislik, max(1, int(img.height * oran))), Image.LANCZOS)


@lru_cache(maxsize=16)
def logo_karti(genislik: int, ic_bosluk: int = 34, yaricap: int = 26) -> Image.Image:
    """Logoyu her zeminde okunur kılan beyaz kart. Logo yoksa işletme adı yazılır."""
    lg = logo(genislik - 2 * ic_bosluk)
    if lg is None:
        f = font("black", int(genislik / 9))
        yuk = int(f.size * 1.6) + 2 * ic_bosluk
        kart = yuvarlak_kutu(genislik, yuk, yaricap, BEYAZ + (255,))
        ImageDraw.Draw(kart).text((genislik / 2, yuk / 2), config.ISLETME_ADI, font=f, fill=METIN_KOYU, anchor="mm")
        return kart
    yuk = lg.height + 2 * ic_bosluk
    kart = yuvarlak_kutu(genislik, yuk, yaricap, BEYAZ + (255,))
    kart.alpha_composite(lg, (ic_bosluk, ic_bosluk))
    return kart


@lru_cache(maxsize=8)
def logo_amblem(yukseklik: int) -> Image.Image | None:
    """Logonun solundaki kırmızı amblemi (yelpaze) ayıklar."""
    yol = config.LOGO_DOSYASI
    if not yol or not Path(yol).exists():
        return None
    img = Image.open(yol).convert("RGBA")
    d = np.asarray(img).astype(np.int16)
    kirmizi = (d[..., 3] > 80) & (d[..., 0] > 150) & (d[..., 1] < 110) & (d[..., 2] < 110)
    satirlar = np.where(kirmizi.any(axis=1))[0]
    if satirlar.size == 0:
        return None
    # Amblem üstteki ilk kırmızı satır bloğu (alttaki kırmızı alt yazı ayrı bir blok)
    ust, alt = satirlar[0], satirlar[0]
    for r in satirlar[1:]:
        if r - alt > 2:
            break
        alt = r
    bant = kirmizi[ust : alt + 1]
    sutun = np.where(bant.any(axis=0))[0]
    sol, sag = sutun[0], sutun[0]
    for s in sutun[1:]:
        if s - sag > 3:
            break
        sag = s
    parca = img.crop((int(sol), int(ust), int(sag) + 1, int(alt) + 1))
    # kırmızı olmayan pikselleri (gri harfler) sil
    maske = Image.fromarray((kirmizi[ust : alt + 1, sol : sag + 1] * 255).astype(np.uint8), "L")
    a = np.minimum(np.asarray(parca.getchannel("A")), np.asarray(maske))
    parca.putalpha(Image.fromarray(a.astype(np.uint8), "L"))
    oran = yukseklik / parca.height
    return parca.resize((max(1, int(parca.width * oran)), yukseklik), Image.LANCZOS)


@lru_cache(maxsize=8)
def kose_rozeti(yukseklik: int = 120) -> Image.Image:
    """Videoların sağ üst köşesindeki beyaz rozet: kırmızı amblem + marka adı (Tayga reel'lerindeki gibi)."""
    amb = logo_amblem(int(yukseklik * 0.5))
    ad = buyuk_harf(config.ISLETME_ADI)
    f = font("bold", int(yukseklik * 0.16))
    olcer = ImageDraw.Draw(Image.new("L", (1, 1)))
    gen = max(int(olcer.textlength(ad, font=f)) + 24, (amb.width if amb else 0) + 24, int(yukseklik * 1.15))
    kart = yuvarlak_kutu(gen, yukseklik, int(yukseklik * 0.12), BEYAZ + (245,))
    if amb is not None:
        kart.alpha_composite(amb, ((gen - amb.width) // 2, int(yukseklik * 0.12)))
    ImageDraw.Draw(kart).text((gen / 2, yukseklik * 0.82), ad, font=f, fill=VURGU, anchor="mm")
    return kart


def konum_ikonu(cap: int, renk_=BEYAZ) -> Image.Image:
    """Harita iğnesi ikonu."""
    s = cap * SS
    b = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    c = ImageDraw.Draw(b)
    r = s * 0.34
    cx, cy = s / 2, s * 0.38
    c.ellipse([cx - r, cy - r, cx + r, cy + r], fill=renk_ + (255,))
    c.polygon([(cx - r * 0.82, cy + r * 0.55), (cx + r * 0.82, cy + r * 0.55), (cx, s * 0.97)], fill=renk_ + (255,))
    ic = r * 0.42
    c.ellipse([cx - ic, cy - ic, cx + ic, cy + ic], fill=(0, 0, 0, 0))
    return b.resize((cap, cap), Image.LANCZOS)


def filigran(metin: str, yukseklik: int, renk_, saydamlik: int = 255) -> Image.Image:
    """Dev harflerle marka adı (Tayga gönderilerindeki arka plan 'TAYGA' yazısı)."""
    f = font("black", int(yukseklik * 1.25))
    olcer = ImageDraw.Draw(Image.new("L", (1, 1)))
    bbox = olcer.textbbox((0, 0), metin, font=f)
    k = Image.new("RGBA", (bbox[2] - bbox[0] + 20, bbox[3] - bbox[1] + 20), (0, 0, 0, 0))
    ImageDraw.Draw(k).text((10 - bbox[0], 10 - bbox[1]), metin, font=f, fill=renk_ + (saydamlik,))
    return k


# ---------------- metin ----------------

def buyuk_harf(metin: str) -> str:
    """Türkçe büyük harf: i → İ, ı → I (Python'un upper() i'yi I yapar)."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def satirlara_bol(metin: str, f: ImageFont.FreeTypeFont, max_gen: int) -> list[str]:
    """Kelimeleri piksel genişliğine göre satırlara böler."""
    olcer = ImageDraw.Draw(Image.new("L", (1, 1)))
    satirlar: list[str] = []
    for paragraf in metin.split("\n"):
        mevcut = ""
        for kelime in paragraf.split():
            deneme = (mevcut + " " + kelime).strip()
            if olcer.textlength(deneme, font=f) <= max_gen or not mevcut:
                mevcut = deneme
            else:
                satirlar.append(mevcut)
                mevcut = kelime
        if mevcut:
            satirlar.append(mevcut)
    return satirlar


def sigan_font(metin: str, agirlik: str, max_gen: int, max_satir: int, baslangic: int, en_kucuk: int = 28):
    """Metni en fazla max_satir satıra sığdıran en büyük fontu bulur."""
    for boyut in range(baslangic, en_kucuk - 1, -2):
        f = font(agirlik, boyut)
        satirlar = satirlara_bol(metin, f, max_gen)
        if len(satirlar) <= max_satir:
            return f, satirlar
    f = font(agirlik, en_kucuk)
    return f, satirlara_bol(metin, f, max_gen)


def metin_katmani(satirlar: list[str], f: ImageFont.FreeTypeFont, renk_, satir_araligi: float = 1.15,
                  hiza: str = "sol", genislik: int | None = None) -> Image.Image:
    olcer = ImageDraw.Draw(Image.new("L", (1, 1)))
    gen = genislik or int(max((olcer.textlength(s, font=f) for s in satirlar), default=1)) + 4
    adim = int(f.size * satir_araligi)
    yuk = adim * len(satirlar) + int(f.size * 0.35)
    k = Image.new("RGBA", (gen, max(1, yuk)), (0, 0, 0, 0))
    c = ImageDraw.Draw(k)
    for i, s in enumerate(satirlar):
        if hiza == "orta":
            c.text((gen / 2, i * adim), s, font=f, fill=renk_ + (255,), anchor="ma")
        else:
            c.text((0, i * adim), s, font=f, fill=renk_ + (255,), anchor="la")
    return k


def konturlu_metin(satirlar: list[str], f: ImageFont.FreeTypeFont, renk_=BEYAZ, kontur=(0, 0, 0),
                   kalinlik: int = 6, satir_araligi: float = 1.15, genislik: int | None = None) -> Image.Image:
    """Altyazı tarzı: beyaz yazı + koyu kontur + yumuşak gölge, ortalı."""
    olcer = ImageDraw.Draw(Image.new("L", (1, 1)))
    gen = genislik or int(max((olcer.textlength(s, font=f) for s in satirlar), default=1)) + 4 * kalinlik
    adim = int(f.size * satir_araligi)
    yuk = adim * len(satirlar) + int(f.size * 0.35) + 2 * kalinlik
    k = Image.new("RGBA", (gen, yuk), (0, 0, 0, 0))
    c = ImageDraw.Draw(k)
    for i, s in enumerate(satirlar):
        c.text((gen / 2, kalinlik + i * adim), s, font=f, fill=renk_ + (255,), anchor="ma",
               stroke_width=kalinlik, stroke_fill=kontur + (255,))
    g, fark = golge(k, 14, 0.5, (0, 6))
    sonuc = Image.new("RGBA", g.size, (0, 0, 0, 0))
    sonuc.alpha_composite(g)
    sonuc.alpha_composite(k, (-fark[0], -fark[1]))
    return sonuc


def yapistir(tuval: Image.Image, katman: Image.Image, xy: tuple[float, float], saydamlik: float = 1.0) -> None:
    """RGBA katmanı saydamlıkla birlikte RGB/RGBA tuvale yapıştırır."""
    if saydamlik <= 0.003:
        return
    if saydamlik < 0.997:
        katman = katman.copy()
        katman.putalpha(katman.getchannel("A").point(lambda v: int(v * saydamlik)))
    tuval.paste(katman, (int(round(xy[0])), int(round(xy[1]))), katman)


# ---------------- MP4 yazma ----------------

def ses_var_mi(yol: Path) -> bool:
    """Dosyada ses kanalı var mı (ffmpeg çıktısından)."""
    import subprocess

    import imageio_ffmpeg

    p = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(yol)],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return "Audio:" in p.stderr


def mp4_yaz(kare_fn, sure: float, hedef: Path, fps: int = 30, boyut: tuple[int, int] = (1080, 1920),
            ses: Path | None = None) -> Path:
    """kare_fn(t) -> PIL RGB görüntüsünü her kare için çağırıp H.264 MP4 yazar.

    ses verilirse (ör. çekim videosunun kendi sesi) o kullanılır; yoksa VIDEO_MUZIK.
    """
    import imageio_ffmpeg

    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(".tmp.mp4")
    if ses is not None and ses_var_mi(ses):
        muzik = ses
    else:
        muzik = config.VIDEO_MUZIK if config.VIDEO_MUZIK and Path(config.VIDEO_MUZIK).exists() else None
    cikis = ["-movflags", "+faststart", "-t", f"{sure}", "-preset", "slow", "-crf", "18"]
    if muzik:
        cikis += ["-af", f"afade=t=in:d=0.3,afade=t=out:st={max(0, sure - 1.5)}:d=1.5"]
    yazici = imageio_ffmpeg.write_frames(
        str(gecici), boyut, fps=fps, quality=None, macro_block_size=8, output_params=cikis,
        audio_path=str(muzik) if muzik else None, audio_codec="aac" if muzik else None,
    )
    yazici.send(None)
    try:
        for i in range(int(round(sure * fps))):
            yazici.send(np.asarray(kare_fn(i / fps), dtype=np.uint8).tobytes())
    finally:
        yazici.close()
    gecici.replace(hedef)
    return hedef


# ---------------- hareket eğrileri ----------------

def sinirla(x: float) -> float:
    return max(0.0, min(1.0, x))


def yumusak_cik(x: float) -> float:  # ease-out cubic
    x = sinirla(x)
    return 1 - (1 - x) ** 3


def yumusak_gir_cik(x: float) -> float:  # ease-in-out cubic
    x = sinirla(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def expo_cik(x: float) -> float:
    x = sinirla(x)
    return 1 if x >= 1 else 1 - 2 ** (-10 * x)
