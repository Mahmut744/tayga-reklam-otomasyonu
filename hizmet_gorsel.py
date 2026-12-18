"""Hizmet reklamları için kare (1080x1080) akış görseli — videoyla aynı tasarım dili."""
from pathlib import Path

from PIL import Image, ImageDraw

import config
import tasarim as t_
from kreatif import CTA_ETIKET_DIL, ReklamMetni

W = 1080
SOL = 72


def kare_gorsel(baslik: str, metin: ReklamMetni, hedef: Path, dil: str = "tr") -> Path:
    V, K = t_.VURGU, t_.KOYU
    tuval = t_.gradyan(W, W, t_.karistir(K, (255, 255, 255), 0.08), K, 110).convert("RGBA")
    tuval.alpha_composite(t_.yelpaze(W, W, (-30, W + 30), V, cizgi=22, aralik=2.8, baslangic=-86, kalinlik=3, saydamlik=60))
    isik = t_.isik(1100, V, 0.28)
    tuval.alpha_composite(isik, (-560, 380))

    # logo kartı
    kart = t_.logo_karti(380, ic_bosluk=24, yaricap=20)
    gol, fark = t_.golge(kart, 20, 0.45)
    tuval.alpha_composite(gol, (SOL + fark[0], 64 + fark[1]))
    tuval.alpha_composite(kart, (SOL, 64))

    serit_y = W - 150

    # başlık (kanca, yoksa hizmet adı) + faydalar: logo ile alt şerit arasında dikey ortalanır
    # Önce 2 satıra sığdırmayı dene (daha ferah); olmuyorsa 3 satır
    f, satirlar = t_.sigan_font(metin.kanca or baslik, "black", W - 2 * SOL, 2, 92, 68)
    if len(satirlar) > 2:
        f, satirlar = t_.sigan_font(metin.kanca or baslik, "black", W - 2 * SOL, 3, 84, 48)
    yazi = t_.metin_katmani(satirlar, f, t_.BEYAZ, 1.1)
    ikon_cap = 60
    ikon = t_.onay_ikonu(ikon_cap)
    maddeler = []
    for madde in (metin.maddeler or [])[:3]:
        mf, ms = t_.sigan_font(madde, "semi", W - 2 * SOL - 90, 1, 46, 30)
        maddeler.append(t_.metin_katmani(ms, mf, t_.karistir(t_.BEYAZ, K, 0.06)))
    madde_adim = [max(m.height, ikon_cap) + 24 for m in maddeler]
    blok = 10 + 44 + yazi.height + 50 + sum(madde_adim)
    ust = 64 + kart.height
    y = ust + max(50, (serit_y - ust - blok) // 2)

    ImageDraw.Draw(tuval).rectangle([SOL, y, SOL + 120, y + 10], fill=V)
    y += 10 + 44
    tuval.alpha_composite(yazi, (SOL, y))
    y += yazi.height + 50
    for m, adim in zip(maddeler, madde_adim):
        tuval.alpha_composite(ikon, (SOL, y + (m.height - ikon_cap) // 2 - 2))
        tuval.alpha_composite(m, (SOL + 88, y))
        y += adim

    # alt beyaz şerit: telefon + buton
    serit = Image.new("RGBA", (W, 150), t_.BEYAZ + (255,))
    tuval.alpha_composite(serit, (0, serit_y))
    ImageDraw.Draw(tuval).rectangle([0, serit_y, W, serit_y + 8], fill=V)
    if config.ISLETME_TELEFON:
        ti = t_.telefon_ikonu(64)
        tuval.alpha_composite(ti, (SOL, serit_y + 8 + (142 - 64) // 2))
        tel = t_.metin_katmani([config.ISLETME_TELEFON], t_.font("black", 50), t_.METIN_KOYU)
        tuval.alpha_composite(tel, (SOL + 84, serit_y + 8 + (142 - tel.height) // 2 + 4))
    etiket = CTA_ETIKET_DIL.get(dil, CTA_ETIKET_DIL["tr"]).get(metin.cta, "Bize Ulaşın")
    bf = t_.font("bold", 38)
    bgen = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(etiket + "  →", font=bf)) + 80
    buton = t_.yuvarlak_kutu(bgen, 88, 44, V + (255,))
    ImageDraw.Draw(buton).text((bgen / 2, 43), etiket + "  →", font=bf, fill=t_.BEYAZ, anchor="mm")
    tuval.alpha_composite(buton, (W - SOL - bgen, serit_y + 8 + (142 - 88) // 2))

    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.convert("RGB").save(hedef, "JPEG", quality=94)
    return hedef
