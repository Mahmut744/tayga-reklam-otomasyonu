"""Tayga'nın Instagram hesabındaki (@taygaturkey) gönderi ve reel tarzında kreatifler.

Hesaptan çıkarılan tasarım dili
  Gönderi (4:5): üstte kırmızı→antrasit zemin ve dev, silik "TAYGA" yazısı (varsa fotoğraf),
                 ortada beyaz panel: solda hizmet adı + kısa açıklama + "Sorunuz mu var?" + kırmızı buton,
                 sağda kırmızı kutuda 3 madde, en altta siyah şerit: konum iğnesi + adres.
  Reel (9:16)  : sağ üstte beyaz köşe rozeti (amblem + marka), konuşan kişide alt bant (isim siyah kutu,
                 unvan kırmızı kutu), konturlu beyaz altyazılar, beyaz WhatsApp hapı, beyaz zeminde
                 kayan ülke seçici (Pakistan, Hindistan, Nepal…).

Reel iki şekilde üretilir
  * urunler.csv'de 'cekim' sütununa kendi çektiğiniz dikey video verilirse onun üstüne
    tüm grafikler (rozet, alt bant, başlık, maddeler, WhatsApp, ülke seçici) bindirilir ve videonun
    sesi korunur; sonuna 3.5 sn kapanış kartı eklenir.
  * Çekim yoksa aynı grafik dil hareketli markalı zeminde 16 sn'lik bir reel olarak üretilir.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import config
import tasarim as t_
from kreatif import CTA_ETIKET_DIL, ReklamMetni

V = t_.VURGU
SIYAH = (14, 14, 16)
ANTRASIT = (52, 53, 58)
MARKA_KISA = t_.buyuk_harf(config.ISLETME_ADI.split()[0] if config.ISLETME_ADI else "MARKA")
VARSAYILAN_ULKELER = ["Pakistan", "Hindistan", "Nepal", "Sri Lanka", "Özbekistan", "Kırgızistan"]


def _olcer():
    return ImageDraw.Draw(Image.new("L", (1, 1)))


def _cta(metin: ReklamMetni, dil: str) -> str:
    return CTA_ETIKET_DIL.get(dil, CTA_ETIKET_DIL["tr"]).get(metin.cta, "Bize Ulaşın")


def marka_zemini(gen: int, yuk: int, filigran_kayma: float = 0.0) -> Image.Image:
    """Kırmızı (sol) → antrasit (sağ) çapraz zemin + dev silik marka yazısı."""
    koyu_kirmizi = t_.karistir(V, (0, 0, 0), 0.12)
    z = t_.gradyan(gen, yuk, koyu_kirmizi, ANTRASIT, 20).convert("RGBA")
    # kırmızının sağa doğru keskinleşen geçişi
    y, x = np.mgrid[0:yuk, 0:gen].astype(np.float32)
    t = np.clip((x / gen - 0.35 - (y / yuk) * 0.25) * 2.2, 0, 1)
    a = (t * 255).astype(np.uint8)
    ust = Image.new("RGBA", (gen, yuk), ANTRASIT + (255,))
    ust.putalpha(Image.fromarray(a, "L"))
    z.alpha_composite(ust)
    fl = t_.filigran(MARKA_KISA, int(yuk * 0.42), (0, 0, 0), 60)
    oran = (gen * 1.25) / fl.width
    fl = fl.resize((int(fl.width * oran), int(fl.height * oran)), Image.LANCZOS)
    z.alpha_composite(fl, (int(-gen * 0.08 + filigran_kayma), int(-fl.height * 0.18)))
    return z


def alt_bant(ust: str, alt: str, olcek: float = 1.0) -> Image.Image:
    """Reel'lerdeki isim bandı: üstte siyah kutuda kalın beyaz isim, altta kırmızı kutuda unvan."""
    f1 = t_.font("black", int(54 * olcek))
    f2 = t_.font("bold", int(34 * olcek))
    o = _olcer()
    ic = int(20 * olcek)
    g1 = int(o.textlength(t_.buyuk_harf(ust), font=f1)) + 2 * ic
    g2 = int(o.textlength(t_.buyuk_harf(alt), font=f2)) + 2 * ic if alt else 0
    y1, y2 = int(78 * olcek), int(50 * olcek) if alt else 0
    k = Image.new("RGBA", (max(g1, g2 + int(10 * olcek)), y1 + y2), (0, 0, 0, 0))
    c = ImageDraw.Draw(k)
    c.rectangle([0, 0, g1, y1], fill=SIYAH + (235,))
    c.text((ic, y1 / 2), t_.buyuk_harf(ust), font=f1, fill=t_.BEYAZ, anchor="lm")
    if alt:
        x = int(10 * olcek)
        c.rectangle([x, y1, x + g2, y1 + y2], fill=V + (255,))
        c.text((x + ic, y1 + y2 / 2), t_.buyuk_harf(alt), font=f2, fill=t_.BEYAZ, anchor="lm")
    g, fark = t_.golge(k, 16, 0.4, (0, 8))
    s = Image.new("RGBA", g.size, (0, 0, 0, 0))
    s.alpha_composite(g)
    s.alpha_composite(k, (-fark[0], -fark[1]))
    s.info["fark"] = fark
    return s


def whatsapp_hapi(numara: str, yuk: int = 116) -> Image.Image:
    """Beyaz hap: solda kırmızı daire içinde beyaz amblem, yanında numara."""
    f = t_.font("bold", int(yuk * 0.36))
    gen = int(_olcer().textlength(numara, font=f)) + yuk + int(yuk * 0.55)
    k = t_.yuvarlak_kutu(gen, yuk, yuk // 2, t_.BEYAZ + (255,))
    pay = int(yuk * 0.08)
    cap = yuk - 2 * pay
    daire = t_.yuvarlak_kutu(cap, cap, cap // 2, V + (255,))
    amb = t_.logo_amblem(int(cap * 0.5))
    if amb is not None:
        beyaz = Image.new("RGBA", amb.size, t_.BEYAZ + (255,))
        beyaz.putalpha(amb.getchannel("A"))
        daire.alpha_composite(beyaz, ((cap - amb.width) // 2, (cap - amb.height) // 2))
    k.alpha_composite(daire, (pay, pay))
    ImageDraw.Draw(k).text((cap + pay + int(yuk * 0.22), yuk / 2), numara, font=f, fill=t_.METIN_KOYU, anchor="lm")
    g, fark = t_.golge(k, 20, 0.35, (0, 10))
    s = Image.new("RGBA", g.size, (0, 0, 0, 0))
    s.alpha_composite(g)
    s.alpha_composite(k, (-fark[0], -fark[1]))
    return s


def _iletisim_numarasi() -> str:
    return config.WHATSAPP or config.ISLETME_TELEFON


# =====================================================================
# GÖNDERİ (4:5)
# =====================================================================

def gonderi(baslik: str, metin: ReklamMetni, hedef: Path, dil: str = "tr", foto: Path | None = None) -> Path:
    W, H = 1080, 1350
    SOL = 60
    SERIT = 150
    serit_y = H - SERIT

    # ---- beyaz panel içeriği (yükseklik ona göre belirlenir)
    sol_gen = 520
    f, s = t_.sigan_font(baslik, "black", sol_gen, 2, 64, 42)
    baslik_k = t_.metin_katmani(s, f, t_.METIN_KOYU, 1.05)
    alt = metin.gorsel_yazi or metin.aciklama
    f2, s2 = t_.sigan_font(alt, "bold", sol_gen, 2, 38, 28)
    alt_k = t_.metin_katmani(s2, f2, V, 1.12)
    soru_k = t_.metin_katmani(["Sorunuz mu var?", "Size yardımcı olalım."] if dil == "tr"
                              else ["Have questions?", "We are here to help."], t_.font("bold", 31), t_.METIN_KOYU, 1.2)
    etiket = t_.buyuk_harf(_cta(metin, dil))
    bf = t_.font("black", 28)
    bgen = int(_olcer().textlength(etiket + "  →", font=bf)) + 64
    buton = t_.yuvarlak_kutu(bgen, 66, 14, V + (255,))
    ImageDraw.Draw(buton).text((bgen / 2, 33), etiket + "  →", font=bf, fill=t_.BEYAZ, anchor="mm")
    sol_yuk = baslik_k.height + 14 + alt_k.height + 34 + max(soru_k.height, 0) + 22 + buton.height

    # sağ kırmızı kutu: maddeler
    kutu_gen = W - SOL - (SOL + sol_gen + 40)
    ikon_cap = 46
    satirlar = []
    for madde in (metin.maddeler or [])[:3]:
        mf, ms = t_.sigan_font(madde, "semi", kutu_gen - 2 * 30 - ikon_cap - 18, 2, 32, 24)
        satirlar.append(t_.metin_katmani(ms, mf, t_.BEYAZ, 1.12))
    ic = 30
    satir_yuk = [max(k.height, ikon_cap) for k in satirlar]
    kutu_yuk = 2 * ic + sum(satir_yuk) + 34 * max(0, len(satirlar) - 1)
    kutu = t_.yuvarlak_kutu(kutu_gen, kutu_yuk, 26, V + (255,))
    y = ic
    for i, (k, sy) in enumerate(zip(satirlar, satir_yuk)):
        kutu.alpha_composite(t_.onay_ikonu(ikon_cap, zemin=t_.BEYAZ, isaret=V), (ic, y + (sy - ikon_cap) // 2))
        kutu.alpha_composite(k, (ic + ikon_cap + 18, y + (sy - k.height) // 2 + 2))
        y += sy
        if i < len(satirlar) - 1:
            ImageDraw.Draw(kutu).line([ic, y + 17, kutu_gen - ic, y + 17], fill=(255, 255, 255, 90), width=2)
            y += 34

    pad = 46
    panel_yuk = max(sol_yuk, kutu_yuk) + 2 * pad
    panel_y = serit_y - panel_yuk

    # ---- üst bölge
    tuval = marka_zemini(W, H)
    if foto is not None and Path(foto).exists():
        img = Image.open(foto).convert("RGB")
        hedef_yuk = panel_y + 60
        oran = max(W / img.width, hedef_yuk / img.height)
        img = img.resize((int(img.width * oran) + 1, int(img.height * oran) + 1), Image.LANCZOS)
        x0 = (img.width - W) // 2
        tuval.paste(img.crop((x0, 0, x0 + W, hedef_yuk)), (0, 0))
    else:
        # fotoğraf yoksa: kanca cümlesi büyük beyaz yazı
        kanca = metin.kanca or baslik
        rozet_h = 130
        bolge_ust, bolge_alt = 60 + rozet_h + 30, panel_y - 40
        kf, ks = t_.sigan_font(kanca, "black", W - 2 * SOL - 40, 3, 96, 52)
        kk = t_.metin_katmani(ks, kf, t_.BEYAZ, 1.08)
        g, fark = t_.golge(kk, 18, 0.45, (0, 8))
        ky = bolge_ust + max(0, (bolge_alt - bolge_ust - kk.height - 34) // 2) + 34
        ImageDraw.Draw(tuval).rectangle([SOL, ky - 34, SOL + 110, ky - 24], fill=t_.BEYAZ)
        tuval.alpha_composite(g, (SOL + fark[0], ky + fark[1]))
        tuval.alpha_composite(kk, (SOL, ky))
    rozet = t_.kose_rozeti(130)
    tuval.alpha_composite(rozet, (W - SOL - rozet.width, 50))

    # ---- beyaz panel (üst köşeleri yuvarlak)
    panel = t_.yuvarlak_kutu(W, panel_yuk + 80, 56, t_.BEYAZ + (255,))
    g, fark = t_.golge(panel, 30, 0.35, (0, -6))
    tuval.alpha_composite(g, (fark[0], panel_y + fark[1]))
    tuval.alpha_composite(panel, (0, panel_y))
    y = panel_y + pad + max(0, (max(sol_yuk, kutu_yuk) - sol_yuk) // 2)
    tuval.alpha_composite(baslik_k, (SOL, y))
    y += baslik_k.height + 14
    tuval.alpha_composite(alt_k, (SOL, y))
    y += alt_k.height + 34
    tuval.alpha_composite(soru_k, (SOL, y))
    tuval.alpha_composite(buton, (SOL + sol_gen - bgen if soru_k.width + bgen + 20 < sol_gen else SOL,
                                  y + (soru_k.height - buton.height) // 2 if soru_k.width + bgen + 20 < sol_gen
                                  else y + soru_k.height + 22))
    kx = W - SOL - kutu_gen
    tuval.alpha_composite(kutu, (kx, panel_y + pad + (max(sol_yuk, kutu_yuk) - kutu_yuk) // 2))

    # ---- alt siyah şerit: konum + adres
    c = ImageDraw.Draw(tuval)
    c.rectangle([0, serit_y, W, H], fill=SIYAH)
    satir1 = config.ADRES or config.ISLETME_TELEFON
    satir2 = " · ".join(x for x in [config.ADRES_DETAY, config.ISLETME_TELEFON if config.ADRES else "",
                                    config.WEB_ADRESI] if x)
    f1, f2 = t_.font("bold", 38), t_.font("regular", 27)
    ikon = t_.konum_ikonu(44)
    g1 = int(_olcer().textlength(satir1, font=f1))
    x = (W - (ikon.width + 14 + g1)) // 2
    y1 = serit_y + (48 if satir2 else 75)
    tuval.alpha_composite(ikon, (x, int(y1 - 22)))
    c.text((x + ikon.width + 14, y1), satir1, font=f1, fill=t_.BEYAZ, anchor="lm")
    if satir2:
        c.text((W / 2, y1 + 52), satir2, font=f2, fill=(185, 187, 192), anchor="mm")

    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.convert("RGB").save(hedef, "JPEG", quality=94)
    return hedef


# =====================================================================
# REEL (9:16)
# =====================================================================

W, H = 1080, 1920
FPS = 30
SOL = 90


def _gir(t, bas, sure=0.5, egri=t_.expo_cik):
    return egri((t - bas) / sure)


def _pencere(t, bas, bit, gir=0.35, cik=0.3):
    """bas..bit aralığında 0→1→0 görünürlük."""
    if t < bas or t > bit:
        return 0.0
    return min(t_.yumusak_cik((t - bas) / gir), 1 - t_.yumusak_gir_cik((t - (bit - cik)) / cik) if t > bit - cik else 1)


class TaygaReel:
    def __init__(self, baslik: str, metin: ReklamMetni, dil: str = "tr", cekim: Path | None = None,
                 personel: bool = False):
        self.metin, self.dil, self.baslik = metin, dil, baslik
        self.cekim = cekim
        self.ulkeler = (config.PERSONEL_ULKELERI or VARSAYILAN_ULKELER) if personel else []

        # ---- çekim varsa kareleri sırayla okunur
        self._kareler = None
        self._son_kare = None
        if cekim is not None:
            import imageio_ffmpeg

            gen = imageio_ffmpeg.read_frames(
                str(cekim), output_params=["-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,"
                                                  f"crop={W}:{H},fps={FPS}"])
            meta = next(gen)
            self._kareler = gen
            self.cekim_suresi = min(float(meta.get("duration") or 15), 60.0)
        else:
            self.cekim_suresi = 0.0

        if cekim is not None:
            D = self.cekim_suresi
            self.kapanis = D
            self.sure = D + 3.5
            self.zaman = {
                "kanca": (0.3, min(4.8, D * 0.3)),
                "bant": (0.6, min(5.5, D * 0.35)),
                "maddeler": (min(5.8, D * 0.38), max(min(5.8, D * 0.38) + 1, D - (7.5 if self.ulkeler else 4.5))),
                "whatsapp": (max(0.0, D - (7.0 if self.ulkeler else 4.0)), D + 0.2),
                "ulkeler": (max(0.0, D - 6.0), D - 0.5),
            }
        else:
            self.kapanis = 12.6
            self.sure = 16.0
            self.zaman = {
                "kanca": (0.2, 3.7),
                "bant": (0.5, 9.1 if self.ulkeler else 12.6),
                "maddeler": (3.7, 9.0 if self.ulkeler else 9.6),
                "whatsapp": (9.0, 12.7) if self.ulkeler else (9.6, 12.7),
                "ulkeler": (9.0, 12.5),
                "guven": (9.6, 12.5),
            }

        # ---- zemin (çekim yoksa)
        self.zemin = marka_zemini(W + 400, H).convert("RGB") if cekim is None else None
        self.yelpaze = t_.yelpaze(W, H, (-40, H + 40), t_.BEYAZ, cizgi=22, aralik=2.7, baslangic=-86,
                                  kalinlik=2, saydamlik=28)
        self.isik = t_.isik(1300, (255, 255, 255), 0.07)

        # ---- köşe rozeti
        self.rozet = t_.kose_rozeti(150)

        # ---- kanca (büyük konturlu altyazı)
        kanca = metin.kanca or baslik
        f, s = t_.sigan_font(kanca, "black", W - 2 * SOL, 4, 104 if cekim is None else 84, 56)
        self.kanca = t_.konturlu_metin(s, f, kalinlik=7 if cekim is None else 6, satir_araligi=1.12)

        # ---- alt bant: çekimde konuşan kişi, çekimsizde hizmet adı
        if cekim is not None and config.KONUSMACI_ADI:
            self.bant = alt_bant(config.KONUSMACI_ADI, config.KONUSMACI_UNVAN)
        else:
            self.bant = alt_bant(baslik, config.ISLETME_ADI, 0.85)

        # ---- maddeler
        self.maddeler = []
        for madde in (metin.maddeler or [])[:3]:
            mf, ms = t_.sigan_font(madde, "black", W - 2 * SOL, 3, 88 if cekim is None else 70, 48)
            self.maddeler.append(t_.konturlu_metin(ms, mf, kalinlik=6, satir_araligi=1.12))
        self.onay = t_.onay_ikonu(112)

        # ---- güven (çekimsiz ve ülke seçici yoksa)
        self.guven = []
        for sayi, etiket in list(config.GUVEN_MADDELERI)[:3]:
            self.guven.append(t_.konturlu_metin([f"{sayi} {etiket}"], t_.font("black", 72), kalinlik=6))

        # ---- WhatsApp hapı
        self.wp = whatsapp_hapi(_iletisim_numarasi(), 124)

        # ---- ülke seçici başlığı
        self.ulke_baslik = t_.metin_katmani(["Hangi ülkeden personel?" if dil == "tr" else "Which country?"],
                                            t_.font("black", 58), t_.METIN_KOYU)
        self.ulke_beyaz = self._beyaz_gradyan(1100)

        # ---- kapanış kartı
        self.logo = t_.logo(740) or t_.logo_karti(740)
        f, s = t_.sigan_font(metin.gorsel_yazi or baslik, "black", W - 2 * SOL, 2, 84, 50)
        self.slogan = t_.metin_katmani(s, f, t_.METIN_KOYU, 1.08, "orta", W - 2 * SOL)
        etiket = t_.buyuk_harf(_cta(metin, dil))
        bf = t_.font("black", 50)
        bgen = int(_olcer().textlength(etiket + "  →", font=bf)) + 130
        buton = t_.yuvarlak_kutu(bgen, 124, 22, V + (255,))
        ImageDraw.Draw(buton).text((bgen / 2, 62), etiket + "  →", font=bf, fill=t_.BEYAZ, anchor="mm")
        g, fark = t_.golge(buton, 22, 0.35, (0, 12))
        self.buton = Image.new("RGBA", g.size, (0, 0, 0, 0))
        self.buton.alpha_composite(g)
        self.buton.alpha_composite(buton, (-fark[0], -fark[1]))
        self.adres = None
        if config.ADRES:
            ikon = t_.konum_ikonu(46, V)
            yazi = t_.metin_katmani([config.ADRES], t_.font("bold", 40), t_.METIN_KOYU)
            a = Image.new("RGBA", (ikon.width + 14 + yazi.width, max(ikon.height, yazi.height)), (0, 0, 0, 0))
            a.alpha_composite(ikon, (0, (a.height - ikon.height) // 2))
            a.alpha_composite(yazi, (ikon.width + 14, (a.height - yazi.height) // 2))
            self.adres = a
        self.web = t_.metin_katmani([config.WEB_ADRESI], t_.font("semi", 40), t_.GRI) if config.WEB_ADRESI else None

    @staticmethod
    def _beyaz_gradyan(yuk: int) -> Image.Image:
        a = np.clip(np.linspace(-0.25, 1.6, yuk), 0, 1) ** 0.8
        dizi = np.zeros((yuk, W, 4), np.uint8)
        dizi[..., :3] = 255
        dizi[..., 3] = (a[:, None] * 255).astype(np.uint8)
        return Image.fromarray(dizi, "RGBA")

    # ------------------------------------------------------------------

    def _arka(self, t: float) -> Image.Image:
        if self._kareler is not None and t < self.cekim_suresi:
            try:
                ham = next(self._kareler)
                self._son_kare = Image.frombytes("RGB", (W, H), ham)
            except StopIteration:
                self._kareler = None
        if self.cekim is not None:
            return (self._son_kare or Image.new("RGB", (W, H), SIYAH)).copy()
        kayma = int(200 + 200 * math.sin(t * 0.18))
        tuval = self.zemin.crop((kayma, 0, kayma + W, H))
        tuval.paste(self.isik, (int(300 + 220 * math.sin(t * 0.4)), int(500 + 300 * math.cos(t * 0.3))), self.isik)
        tuval.paste(self.yelpaze, (0, 0), self.yelpaze)
        return tuval

    def kare(self, t: float) -> Image.Image:
        tuval = self._arka(t)
        z = self.zaman

        # kanca
        a = _pencere(t, *z["kanca"])
        if a > 0:
            p = _gir(t, z["kanca"][0], 0.5, t_.yumusak_cik)
            olcek = 0.88 + 0.12 * p
            k = self.kanca.resize((int(self.kanca.width * olcek), int(self.kanca.height * olcek)), Image.BICUBIC)
            y = (760 if self.cekim is None else 300) + self.kanca.height * (1 - olcek) / 2
            t_.yapistir(tuval, k, ((W - k.width) / 2, y), a)

        # alt bant
        a = _pencere(t, *z["bant"], gir=0.45, cik=0.35)
        if a > 0:
            p = _gir(t, z["bant"][0], 0.6)
            fark = self.bant.info.get("fark", (0, 0))
            t_.yapistir(tuval, self.bant, (SOL + fark[0] - 120 * (1 - p), (1330 if self.cekim is None else 1140) + fark[1]), a)

        # maddeler: sırayla
        bas, bit = z["maddeler"]
        if self.maddeler and bas <= t < bit:
            dilim = (bit - bas) / len(self.maddeler)
            i = min(int((t - bas) / dilim), len(self.maddeler) - 1)
            mb = bas + i * dilim
            a = _pencere(t, mb, mb + dilim, 0.25, 0.25)
            p = _gir(t, mb, 0.45, t_.yumusak_cik)
            m = self.maddeler[i]
            olcek = 0.9 + 0.1 * p
            mk = m.resize((int(m.width * olcek), int(m.height * olcek)), Image.BICUBIC)
            yb = 800 if self.cekim is None else 1330
            if self.cekim is None:
                t_.yapistir(tuval, self.onay, ((W - self.onay.width) / 2, yb - 150 + 30 * (1 - p)), a)
            t_.yapistir(tuval, mk, ((W - mk.width) / 2, yb + m.height * (1 - olcek) / 2), a)

        # ülke seçici (beyaz zemin) / güven
        if self.ulkeler:
            self._ulke_secici(tuval, t)
        elif self.cekim is None:
            bas, bit = z["guven"]
            for i, g in enumerate(self.guven):
                a = _pencere(t, bas + i * 0.35, bit, 0.4, 0.3)
                p = _gir(t, bas + i * 0.35, 0.5)
                t_.yapistir(tuval, g, ((W - g.width) / 2, 640 + i * 180 + 40 * (1 - p)), a)

        # WhatsApp hapı
        a = _pencere(t, *z["whatsapp"], gir=0.4, cik=0.3)
        if a > 0:
            p = _gir(t, z["whatsapp"][0], 0.6)
            y = (self.ulke_y() - 300) if self.ulkeler else (1060 if self.cekim is None else 1180)
            t_.yapistir(tuval, self.wp, ((W - self.wp.width) / 2, y + 60 * (1 - p)), a)

        # köşe rozeti (kapanışta logoya yer açar)
        a = _gir(t, 0.0, 0.5) * (1 - _gir(t, self.kapanis, 0.3, t_.yumusak_cik))
        t_.yapistir(tuval, self.rozet, (W - 60 - self.rozet.width, 90), a)

        if t >= self.kapanis:
            self._kapanis(tuval, t)
        return tuval

    def ulke_y(self) -> int:
        return 1180

    def _ulke_secici(self, tuval, t):
        bas, bit = self.zaman["ulkeler"]
        a = _pencere(t, bas, bit, 0.45, 0.35)
        if a <= 0:
            return
        t_.yapistir(tuval, self.ulke_beyaz, (0, H - self.ulke_beyaz.height), a)
        y0 = self.ulke_y()
        t_.yapistir(tuval, self.ulke_baslik, ((W - self.ulke_baslik.width) / 2, y0 - 20), a)
        # liste: her ülkede kısa durarak kayar
        n = len(self.ulkeler)
        adim_sure = max(0.45, (bit - bas - 0.8) / n)
        u = (t - bas - 0.4) / adim_sure
        tam = math.floor(u)
        kesir = t_.yumusak_gir_cik(min(1.0, (u - tam) / 0.45))
        konum = max(0.0, min(n - 1, tam + kesir))
        merkez_y = y0 + 330
        c = ImageDraw.Draw(tuval)
        for i, ad in enumerate(self.ulkeler):
            d = i - konum
            if abs(d) > 3.2:
                continue
            yakin = max(0.0, 1 - abs(d))
            boyut = int(46 + 26 * yakin)
            f = t_.font("black" if yakin > 0.5 else "semi", boyut)
            renk_ = t_.karistir((170, 172, 178), t_.METIN_KOYU, yakin)
            sa = a * max(0.0, 1 - abs(d) / 3.2)
            k = t_.metin_katmani([ad], f, renk_)
            yy = merkez_y + d * 86 - k.height / 2
            t_.yapistir(tuval, k, (W / 2 - 150 + 40 * yakin, yy), sa)
            if yakin > 0.5:
                c.rectangle([W / 2 - 205, merkez_y - 4, W / 2 - 205 + int(34 * yakin), merkez_y + 6],
                            fill=t_.karistir((255, 255, 255), V, a))

    def _kapanis(self, tuval, t):
        p = t_.yumusak_gir_cik((t - self.kapanis) / 0.6)
        ust = int(H - (H - 560) * p)
        panel = Image.new("RGBA", (W, H - ust + 60), t_.BEYAZ + (255,))
        tuval.paste(panel, (0, ust), panel)
        ImageDraw.Draw(tuval).rectangle([0, ust - 14, W, ust], fill=V)
        if p < 0.6:
            return
        k0 = self.kapanis
        a = _gir(t, k0 + 0.45, 0.6)
        t_.yapistir(tuval, self.logo, ((W - self.logo.width) / 2, 690 + 40 * (1 - a)), a)
        a = _gir(t, k0 + 0.6, 0.6)
        t_.yapistir(tuval, self.slogan, (SOL, 910 + 40 * (1 - a)), a)
        y = 910 + self.slogan.height + 50
        a = _gir(t, k0 + 0.75, 0.6)
        if a > 0:
            nabiz = 1 + 0.035 * math.sin((t - k0) * 2 * math.pi * 1.3) if a >= 1 else 1
            olcek = (0.85 + 0.15 * a) * nabiz
            b = self.buton.resize((int(self.buton.width * olcek), int(self.buton.height * olcek)), Image.BICUBIC)
            t_.yapistir(tuval, b, ((W - b.width) / 2, y + self.buton.height / 2 - b.height / 2), a)
        y += self.buton.height + 10
        a = _gir(t, k0 + 0.9, 0.6)
        t_.yapistir(tuval, self.wp, ((W - self.wp.width) / 2, y + 30 * (1 - a)), a)
        y += self.wp.height + 20
        a = _gir(t, k0 + 1.0, 0.6)
        if self.adres is not None:
            t_.yapistir(tuval, self.adres, ((W - self.adres.width) / 2, y + 30 * (1 - a)), a)
            y += 70
        if self.web is not None:
            t_.yapistir(tuval, self.web, ((W - self.web.width) / 2, y + 30 * (1 - a)), a)


def reel_uret(baslik: str, metin: ReklamMetni, hedef: Path, kapak: Path | None = None, dil: str = "tr",
              cekim: Path | None = None, personel: bool = False) -> Path:
    r = TaygaReel(baslik, metin, dil, cekim, personel)
    t_.mp4_yaz(r.kare, r.sure, hedef, FPS, (W, H), ses=cekim)
    if kapak is not None:
        # kapak: kanca görünürken (çekimde son kare kalır; o yüzden yeni nesneyle)
        TaygaReel(baslik, metin, dil, None if cekim is None else cekim, personel).kare(2.2).save(kapak, "JPEG", quality=92)
    return hedef
