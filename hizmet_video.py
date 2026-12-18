"""Hizmet reklamları için kurumsal, dikey (9:16) reklam videosu — 15 sn.

Sahne akışı
  0.0 – 3.4  KANCA     : logo kartı iner, kırmızı çizgi uzar, kanca cümlesi satır satır yükselir
  3.4 – 9.6  HİZMET    : "HİZMETİMİZ" etiketi, hizmet adı, 3 fayda kartı sağdan kayarak gelir
  9.6 – 12.2 GÜVEN     : "Neden …?" + sayarak artan rakamlar (yıl, il, ödül)
 12.2 – 15.0 ÇAĞRI     : beyaz perde yükselir; büyük logo, slogan, nabız gibi atan buton, telefon, web adresi

Zemin: koyu antrasit gradyan + logodaki kırmızı yelpazeyi anımsatan çizgiler + yavaşça gezinen kırmızı ışık.
Önemli her şey Stories/Reels güvenli alanı içinde (üst 250 px ve alt 300 px boş).
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

import config
import tasarim as t_
from kreatif import CTA_ETIKET_DIL, ReklamMetni

W, H = 1080, 1920
FPS = 30
SURE = 15.0
S2, S3, S4 = 3.4, 9.6, 12.2
SOL = 90                 # sol kenar boşluğu
ICERIK = W - 2 * SOL     # içerik genişliği


def _giris(t: float, bas: float, sure: float = 0.6, egri=t_.expo_cik) -> float:
    return egri((t - bas) / sure)


def _cikis(t: float, bas: float, sure: float = 0.3) -> float:
    """1 → 0 (sahne çıkışı)."""
    return 1 - t_.yumusak_gir_cik((t - bas) / sure)


class HizmetVideosu:
    def __init__(self, baslik: str, metin: ReklamMetni, dil: str = "tr"):
        self.metin = metin
        V, K = t_.VURGU, t_.KOYU

        # ---- zemin
        zemin = t_.gradyan(W, H, t_.karistir(K, (255, 255, 255), 0.07), K, 100).convert("RGBA")
        zemin.alpha_composite(t_.yelpaze(W, H, (-40, H + 40), V, cizgi=24, aralik=2.6, baslangic=-86,
                                         kalinlik=3, saydamlik=60))
        self.zemin = zemin.convert("RGB")
        self.isik = t_.isik(1500, V, 0.30)
        self.isik2 = t_.isik(1100, (255, 255, 255), 0.05)

        # ---- logo kartı (sahne 1-3)
        self.logo_kart = t_.logo_karti(430, ic_bosluk=28, yaricap=24)
        g, self.logo_golge_fark = t_.golge(self.logo_kart, 26, 0.45)
        self.logo_golge = g

        # ---- sahne 1: kanca
        kanca = metin.kanca or baslik
        f, satirlar = t_.sigan_font(kanca, "black", ICERIK, 4, 118, 60)
        self.kanca = [t_.metin_katmani([s], f, t_.BEYAZ) for s in satirlar]
        adim = int(f.size * 1.12)
        blok = adim * len(satirlar)
        self.kanca_y0 = int(880 - blok / 2)
        self.kanca_adim = adim
        self.cizgi_y = self.kanca_y0 - 60
        # kancanın altında hizmet adı (bağlam)
        af, asatirlar = t_.sigan_font(baslik, "semi", ICERIK, 2, 54, 36)
        self.alt_baslik = t_.metin_katmani(asatirlar, af, t_.karistir(t_.BEYAZ, K, 0.30), 1.15)
        self.alt_baslik_y = self.kanca_y0 + blok + 50

        # ---- sahne 2: hizmet
        etiket_f = t_.font("bold", 32)
        etiket_metin = "HİZMETİMİZ" if dil == "tr" else "SERVICE"
        gen = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(etiket_metin, font=etiket_f)) + 56
        self.etiket = t_.yuvarlak_kutu(gen, 58, 29, V + (255,))
        ImageDraw.Draw(self.etiket).text((gen / 2, 29), etiket_metin, font=etiket_f, fill=t_.BEYAZ, anchor="mm")

        f, satirlar = t_.sigan_font(baslik, "black", ICERIK, 3, 92, 54)
        self.baslik = t_.metin_katmani(satirlar, f, t_.BEYAZ, 1.1)
        self.baslik_y = 450

        self.kartlar = []  # (katman, y)
        y = self.baslik_y + self.baslik.height + 70
        for madde in (metin.maddeler or [])[:3]:
            kart = self._fayda_karti(madde)
            gol, fark = t_.golge(kart, 24, 0.40, (0, 12))
            birlesik = Image.new("RGBA", gol.size, (0, 0, 0, 0))
            birlesik.alpha_composite(gol)
            birlesik.alpha_composite(kart, (-fark[0], -fark[1]))
            self.kartlar.append((birlesik, SOL + fark[0], y + fark[1]))
            y += kart.height + 34

        # ---- sahne 3: güven
        kisa_ad = config.ISLETME_ADI.split()[0] if config.ISLETME_ADI else "biz"
        self.neden = t_.metin_katmani([f"Neden {kisa_ad}?" if dil == "tr" else f"Why {kisa_ad}?"],
                                      t_.font("black", 84), t_.BEYAZ)
        self.guven = list(config.GUVEN_MADDELERI)[:3]
        self.guven_etiket = [t_.metin_katmani([e], t_.font("semi", 50), t_.karistir(t_.BEYAZ, K, 0.12))
                             for _, e in self.guven]

        # ---- sahne 4: çağrı (beyaz perde)
        perde = Image.new("RGBA", (W, H), t_.BEYAZ + (255,))
        perde.alpha_composite(t_.yelpaze(W, H, (-40, H + 40), V, cizgi=24, aralik=2.6, baslangic=-86,
                                         kalinlik=3, saydamlik=38))
        perde.alpha_composite(t_.yelpaze(W, H, (W + 40, -40), V, cizgi=14, aralik=2.6, baslangic=94,
                                         kalinlik=3, saydamlik=26))
        self.perde = perde
        self.buyuk_logo = t_.logo(760)
        if self.buyuk_logo is None:
            self.buyuk_logo = t_.logo_karti(760)
        f, satirlar = t_.sigan_font(metin.gorsel_yazi, "black", ICERIK, 2, 96, 56)
        self.slogan = t_.metin_katmani(satirlar, f, t_.METIN_KOYU, 1.1, "orta", ICERIK)

        etiket = CTA_ETIKET_DIL.get(dil, CTA_ETIKET_DIL["tr"]).get(metin.cta, "Bize Ulaşın")
        bf = t_.font("bold", 54)
        bgen = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(etiket, font=bf)) + 150
        buton = t_.yuvarlak_kutu(bgen, 132, 66, V + (255,))
        ImageDraw.Draw(buton).text((bgen / 2, 64), etiket + "  →", font=bf, fill=t_.BEYAZ, anchor="mm")
        gol, fark = t_.golge(buton, 22, 0.35, (0, 14))
        self.buton = Image.new("RGBA", gol.size, (0, 0, 0, 0))
        self.buton.alpha_composite(gol)
        self.buton.alpha_composite(buton, (-fark[0], -fark[1]))

        self.telefon = None
        if config.ISLETME_TELEFON:
            tf = t_.font("black", 70)
            ikon = t_.telefon_ikonu(78, V)
            yazi = t_.metin_katmani([config.ISLETME_TELEFON], tf, t_.METIN_KOYU)
            tel = Image.new("RGBA", (ikon.width + 22 + yazi.width, max(ikon.height, yazi.height)), (0, 0, 0, 0))
            tel.alpha_composite(ikon, (0, (tel.height - ikon.height) // 2 + 4))
            tel.alpha_composite(yazi, (ikon.width + 22, 0))
            self.telefon = tel
        self.web = t_.metin_katmani([config.WEB_ADRESI], t_.font("semi", 46), t_.GRI) if config.WEB_ADRESI else None

    def _fayda_karti(self, madde: str) -> Image.Image:
        ikon_cap = 76
        ic = 40
        f, satirlar = t_.sigan_font(madde, "semi", ICERIK - 2 * ic - ikon_cap - 30, 2, 54, 36)
        yazi = t_.metin_katmani(satirlar, f, t_.METIN_KOYU, 1.15)
        yuk = max(180, yazi.height + 2 * ic)
        kart = t_.yuvarlak_kutu(ICERIK, yuk, 28, t_.BEYAZ + (255,))
        kart.alpha_composite(t_.onay_ikonu(ikon_cap), (ic, (yuk - ikon_cap) // 2))
        kart.alpha_composite(yazi, (ic + ikon_cap + 28, (yuk - yazi.height) // 2 + 2))
        return kart

    # ------------------------------------------------------------------

    def kare(self, t: float) -> Image.Image:
        tuval = self.zemin.copy()

        # gezinen ışıklar
        t_.yapistir(tuval, self.isik, (-520 + 160 * math.sin(t * 0.45), 900 + 120 * math.cos(t * 0.35)))
        t_.yapistir(tuval, self.isik2, (420 + 90 * math.cos(t * 0.3), -380 + 60 * math.sin(t * 0.4)))

        if t < S4 + 0.6:
            self._logo(tuval, t)
        if t < S2 + 0.05:
            self._kanca(tuval, t)
        if S2 - 0.05 <= t < S3 + 0.05:
            self._hizmet(tuval, t)
        if S3 - 0.05 <= t < S4 + 0.05:
            self._guven(tuval, t)
        if t >= S4:
            self._cagri(tuval, t)
        return tuval

    def _logo(self, tuval, t):
        a = _giris(t, 0.0, 0.7) * (_cikis(t, S4 - 0.1, 0.3) if t > S4 - 0.1 else 1)
        y = 120 - 40 * (1 - _giris(t, 0.0, 0.7))
        x = (W - self.logo_kart.width) / 2
        t_.yapistir(tuval, self.logo_golge, (x + self.logo_golge_fark[0], y + self.logo_golge_fark[1]), a)
        t_.yapistir(tuval, self.logo_kart, (x, y), a)

    def _kanca(self, tuval, t):
        cik = _cikis(t, S2 - 0.3) if t > S2 - 0.3 else 1
        kayma = -50 * (1 - cik)
        # kırmızı çizgi uzar
        uz = _giris(t, 0.35, 0.6)
        if uz > 0:
            ciz = ImageDraw.Draw(tuval)
            ciz.rectangle([SOL, self.cizgi_y + kayma, SOL + int(170 * uz * cik), self.cizgi_y + 12 + kayma],
                          fill=t_.karistir(t_.KOYU, t_.VURGU, cik))
        for i, satir in enumerate(self.kanca):
            p = _giris(t, 0.5 + i * 0.14, 0.65)
            y = self.kanca_y0 + i * self.kanca_adim + 70 * (1 - p) + kayma
            t_.yapistir(tuval, satir, (SOL, y), p * cik)
        p = _giris(t, 0.6 + len(self.kanca) * 0.14 + 0.25, 0.7)
        t_.yapistir(tuval, self.alt_baslik, (SOL, self.alt_baslik_y + 40 * (1 - p) + kayma), p * cik)

    def _hizmet(self, tuval, t):
        cik = _cikis(t, S3 - 0.3) if t > S3 - 0.3 else 1
        kayma = -50 * (1 - cik)
        p = _giris(t, S2 + 0.05, 0.5)
        t_.yapistir(tuval, self.etiket, (SOL - 60 * (1 - p), 358 + kayma), p * cik)
        p = _giris(t, S2 + 0.2, 0.7)
        t_.yapistir(tuval, self.baslik, (SOL, self.baslik_y + 60 * (1 - p) + kayma), p * cik)
        for i, (kart, x, y) in enumerate(self.kartlar):
            p = _giris(t, S2 + 0.9 + i * 0.45, 0.7)
            t_.yapistir(tuval, kart, (x + 300 * (1 - p), y + kayma), p * cik)

    def _guven(self, tuval, t):
        cik = _cikis(t, S4 - 0.3) if t > S4 - 0.3 else 1
        kayma = -50 * (1 - cik)
        p = _giris(t, S3 + 0.05, 0.6)
        t_.yapistir(tuval, self.neden, (SOL, 360 + 50 * (1 - p) + kayma), p * cik)
        sayi_f = t_.font("black", 156)
        for i, ((sayi, _), etiket) in enumerate(zip(self.guven, self.guven_etiket)):
            bas = S3 + 0.35 + i * 0.28
            p = _giris(t, bas, 0.7)
            if p <= 0:
                continue
            y = 560 + i * 330 + kayma
            x = SOL - 70 * (1 - p)
            arti = "+" if sayi.endswith("+") else ""
            try:
                n = int(sayi.rstrip("+"))
                gosterilen = (str(round(n * t_.expo_cik((t - bas) / 1.1))) if n < 1000 else str(n)) + arti
            except ValueError:
                gosterilen = sayi
            sayi_k = t_.metin_katmani([gosterilen], sayi_f, t_.VURGU)
            t_.yapistir(tuval, sayi_k, (x, y), p * cik)
            t_.yapistir(tuval, etiket, (x + 6, y + 182), p * cik)
            if i < len(self.guven) - 1:
                cz = ImageDraw.Draw(tuval)
                cizgi_a = p * cik
                renk = t_.karistir(t_.KOYU, (255, 255, 255), 0.16 * cizgi_a)
                cz.rectangle([SOL, y + 290, SOL + int(ICERIK * p), y + 292], fill=renk)

    def _cagri(self, tuval, t):
        p = t_.yumusak_gir_cik((t - S4) / 0.6)
        y_perde = int(H * (1 - p))
        if y_perde < H:
            tuval.paste(self.perde.crop((0, 0, W, H - y_perde)), (0, y_perde), self.perde.crop((0, 0, W, H - y_perde)))
            if p < 1:  # perdenin kırmızı ön kenarı
                ImageDraw.Draw(tuval).rectangle([0, y_perde - 16, W, y_perde], fill=t_.VURGU)
        if p < 0.6:
            return
        a = _giris(t, S4 + 0.45, 0.7)
        lg = self.buyuk_logo
        t_.yapistir(tuval, lg, ((W - lg.width) / 2, 470 + 40 * (1 - a)), a)

        a = _giris(t, S4 + 0.6, 0.7)
        t_.yapistir(tuval, self.slogan, (SOL, 790 + 50 * (1 - a)), a)
        cz = ImageDraw.Draw(tuval)
        if a > 0:
            gen = int(150 * a)
            yb = 790 + self.slogan.height + 26
            cz.rectangle([W / 2 - gen / 2, yb, W / 2 + gen / 2, yb + 10], fill=t_.VURGU)

        a = _giris(t, S4 + 0.8, 0.6)
        if a > 0:
            olcek = (0.85 + 0.15 * a) * (1 + 0.035 * math.sin((t - S4) * 2 * math.pi * 1.3)) if a >= 1 else 0.85 + 0.15 * a
            b = self.buton.resize((int(self.buton.width * olcek), int(self.buton.height * olcek)), Image.BICUBIC)
            t_.yapistir(tuval, b, ((W - b.width) / 2, 1215 - b.height / 2), a)

        if self.telefon is not None:
            a = _giris(t, S4 + 0.95, 0.6)
            t_.yapistir(tuval, self.telefon, ((W - self.telefon.width) / 2, 1370 + 30 * (1 - a)), a)
        if self.web is not None:
            a = _giris(t, S4 + 1.05, 0.6)
            t_.yapistir(tuval, self.web, ((W - self.web.width) / 2, 1490 + 30 * (1 - a)), a)


def video_uret(baslik: str, metin: ReklamMetni, hedef: Path, kapak: Path | None = None, dil: str = "tr") -> Path:
    v = HizmetVideosu(baslik, metin, dil)
    t_.mp4_yaz(v.kare, SURE, hedef, FPS, (W, H))
    if kapak is not None:
        v.kare(7.0).save(kapak, "JPEG", quality=92)
    return hedef
