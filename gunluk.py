"""Günlük içerik akışı: her gün 1 reel + 1 gönderi → onay → Facebook/Instagram paylaşımı + reklam.

Komutlar
  python gunluk.py olustur icerik.json   içerikten reel ve gönderiyi üretir, onay bekler
  python gunluk.py yayinla [TARİH]       onaylanan günü paylaşır ve reklamlarını açar
  python gunluk.py durum [TARİH]         günün planını gösterir
  python gunluk.py gecmis [GÜN]          son günlerde hangi hizmet/konu işlendi (tekrar etmemek için)
  python gunluk.py rapor [GÜN]           son günlerin reklam sonuçları (harcama, tıklama)
  python gunluk.py baglanti              Meta bağlantısını test eder (hiçbir şey paylaşmaz)

icerik.json biçimi
{
  "reel":    {"urun_kodu": "FABRIKA_PERSONEL", "konu": "kısa konu notu",
              "metin": {"ana_metin": "...", "baslik": "...", "aciklama": "...", "gorsel_yazi": "...",
                        "cta": "CONTACT_US", "kanca": "...", "maddeler": ["...", "...", "..."]},
              "hashtagler": ["#YabancıPersonel", "..."]},
  "gonderi": { ...aynı alanlar... }
}
"""
import json
import shutil
import sys
import time
from datetime import date, datetime, timedelta

import config
import kreatif
import meta_ads
import meta_paylasim
import veri
import video
from kreatif import ReklamMetni

TURLER = ("reel", "gonderi")


def _klasor(tarih: str):
    return config.GUNLUK_KLASORU / tarih


def _plan_oku(tarih: str) -> dict:
    yol = _klasor(tarih) / "plan.json"
    if not yol.exists():
        raise SystemExit(f"{tarih} için plan yok. Önce: python gunluk.py olustur icerik.json")
    return json.loads(yol.read_text(encoding="utf-8"))


def _plan_yaz(plan: dict) -> None:
    k = _klasor(plan["tarih"])
    k.mkdir(parents=True, exist_ok=True)
    (k / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")


def _aciklama(metin: dict, hashtagler: list[str]) -> str:
    """Instagram/Facebook paylaşım metni."""
    satirlar = [metin["ana_metin"].strip(), ""]
    iletisim = []
    if config.WHATSAPP:
        iletisim.append(f"📲 WhatsApp: {config.WHATSAPP}")
    if config.ISLETME_TELEFON:
        iletisim.append(f"📞 {config.ISLETME_TELEFON}")
    if config.WEB_ADRESI:
        iletisim.append(f"🌐 {config.WEB_ADRESI}")
    if config.ADRES:
        iletisim.append(f"📍 {config.ADRES}")
    satirlar += iletisim
    if hashtagler:
        satirlar += ["", " ".join(h if h.startswith("#") else "#" + h for h in hashtagler)]
    return "\n".join(satirlar).strip()


def olustur(icerik_yolu: str, tarih: str | None = None) -> dict:
    tarih = tarih or date.today().isoformat()
    icerik = json.loads(open(icerik_yolu, encoding="utf-8").read())
    k = _klasor(tarih)
    if (k / "plan.json").exists() and _plan_oku(tarih).get("durum") == "yayinlandi":
        raise SystemExit(f"{tarih} zaten yayınlandı; üzerine yazılmaz.")
    k.mkdir(parents=True, exist_ok=True)
    plan = {"tarih": tarih, "durum": "onay_bekliyor", "olusturuldu": datetime.now().isoformat(timespec="seconds")}
    for tur in TURLER:
        parca = icerik[tur]
        urun = veri.urun_bul(parca["urun_kodu"])
        if urun is None:
            raise SystemExit(f"Ürün kodu bulunamadı: {parca['urun_kodu']}")
        taslak = kreatif.taslak_olustur(urun, hazir_metin=ReklamMetni(**parca["metin"]))
        taslak["gunluk_butce_tl"] = config.GUNLUK_REKLAM_BUTCESI_TL
        taslak["reklam_sure_gun"] = config.REKLAM_SURE_GUN
        if tur == "reel":
            video.taslak_videosu_uret(taslak)
            taslak["format"] = "video"
            shutil.copy(veri.video_yolu(taslak["id"]), k / "reel.mp4")
            shutil.copy(veri.kapak_yolu(taslak["id"]), k / "reel_kapak.jpg")
        else:
            shutil.copy(veri.gorsel_yolu(taslak["id"]), k / "gonderi.jpg")
        veri.taslak_kaydet(taslak)
        plan[tur] = {
            "taslak_id": taslak["id"],
            "urun_kodu": urun.kod,
            "urun_adi": urun.urun_adi,
            "konu": parca.get("konu", ""),
            # paylaşım açıklaması reklam metni sınırına (300) takılmasın: tam metin
            "aciklama": _aciklama({**taslak["metin"], "ana_metin": parca.get("paylasim_metni") or parca["metin"]["ana_metin"]},
                                  parca.get("hashtagler", [])),
            "paylasim": None,
            "reklam": None,
        }
        time.sleep(1.1)  # taslak kimlikleri saniyeye göre
    _plan_yaz(plan)
    durum(tarih)
    return plan


def yayinla(tarih: str | None = None) -> dict:
    tarih = tarih or date.today().isoformat()
    plan = _plan_oku(tarih)
    hatalar = []
    for tur in TURLER:
        p = plan[tur]
        taslak = veri.taslak_oku(p["taslak_id"])
        # 1) organik paylaşım
        if not p.get("paylasim"):
            try:
                if tur == "reel":
                    p["paylasim"] = meta_paylasim.reel_paylas(veri.video_yolu(taslak["id"]), p["aciklama"])
                else:
                    p["paylasim"] = meta_paylasim.gonderi_paylas(veri.gorsel_yolu(taslak["id"]), p["aciklama"])
            except meta_paylasim.PaylasimHatasi as e:
                hatalar.append(f"{tur} paylaşımı: {e}")
            _plan_yaz(plan)
        # 2) reklam: oluştur (PAUSED) ve aktif et
        if not p.get("reklam"):
            try:
                if not (taslak.get("meta") or {}).get("reklam_id"):
                    taslak = meta_ads.yayina_hazirla(taslak)
                taslak = meta_ads.durum_degistir(taslak, True)
                m = taslak["meta"]
                p["reklam"] = {"reklam_id": m["reklam_id"], "kampanya_id": m["kampanya_id"],
                               "dry_run": m.get("dry_run", False),
                               "butce_tl": taslak["gunluk_butce_tl"], "sure_gun": taslak.get("reklam_sure_gun")}
            except meta_ads.MetaHatasi as e:
                hatalar.append(f"{tur} reklamı: {e}")
            _plan_yaz(plan)
    plan["durum"] = "yayinlandi" if not hatalar else "kismen"
    plan["hatalar"] = hatalar
    plan["yayinlandi"] = datetime.now().isoformat(timespec="seconds")
    _plan_yaz(plan)
    durum(tarih)
    return plan


def durum(tarih: str | None = None) -> None:
    tarih = tarih or date.today().isoformat()
    plan = _plan_oku(tarih)
    k = _klasor(tarih)
    print(f"=== {tarih} | durum: {plan['durum']} | {'TEST MODU (Meta’ya gönderilmez)' if config.DRY_RUN else 'GERÇEK MOD'}")
    for tur in TURLER:
        p = plan[tur]
        dosya = k / ("reel.mp4" if tur == "reel" else "gonderi.jpg")
        print(f"\n--- {tur.upper()}: {p['urun_adi']} ({p['urun_kodu']}) — {p.get('konu', '')}")
        print(f"dosya: {dosya}")
        print(f"paylaşım: {p.get('paylasim') or '-'}")
        print(f"reklam: {p.get('reklam') or '-'}")
        print("açıklama:\n" + p["aciklama"])
    print(f"\nReklam bütçesi: her biri günlük {config.GUNLUK_REKLAM_BUTCESI_TL:.0f} TL, {config.REKLAM_SURE_GUN} gün "
          f"(bu gün için en fazla {2 * config.GUNLUK_REKLAM_BUTCESI_TL * config.REKLAM_SURE_GUN:.0f} TL)")
    for h in plan.get("hatalar", []):
        print("HATA:", h)


def gecmis(gun: int = 14) -> None:
    if not config.GUNLUK_KLASORU.exists():
        print("Henüz geçmiş yok.")
        return
    for k in sorted(config.GUNLUK_KLASORU.iterdir())[-gun:]:
        if not (k / "plan.json").exists():
            continue
        p = json.loads((k / "plan.json").read_text(encoding="utf-8"))
        print(f"{p['tarih']} [{p['durum']}] reel: {p['reel']['urun_kodu']} — {p['reel'].get('konu', '')} | "
              f"gönderi: {p['gonderi']['urun_kodu']} — {p['gonderi'].get('konu', '')}")


def rapor(gun: int = 7) -> None:
    sinir = date.today() - timedelta(days=gun)
    if not config.GUNLUK_KLASORU.exists():
        print("Henüz rapor yok.")
        return
    for k in sorted(config.GUNLUK_KLASORU.iterdir()):
        if not (k / "plan.json").exists() or k.name < sinir.isoformat():
            continue
        p = json.loads((k / "plan.json").read_text(encoding="utf-8"))
        for tur in TURLER:
            if not p[tur].get("reklam"):
                continue
            try:
                sonuc = meta_ads.performans(veri.taslak_oku(p[tur]["taslak_id"]))
            except meta_ads.MetaHatasi as e:
                sonuc = f"alınamadı: {e}"
            print(f"{p['tarih']} {tur}: {p[tur]['urun_adi']} → {sonuc if sonuc is not None else 'test modu, veri yok'}")


def baglanti() -> None:
    if config.DRY_RUN:
        print("TEST MODU açık (DRY_RUN=true): Meta'ya bağlanılmıyor.")
    eksik = sorted(set(meta_paylasim.eksikler() + config.meta_eksikler()))
    if eksik:
        print("Eksik .env ayarları:", ", ".join(eksik))
        return
    try:
        print("Bağlantı tamam:", meta_paylasim.baglanti_testi())
    except meta_paylasim.PaylasimHatasi as e:
        print("Bağlantı hatası:", e)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if not a:
        print(__doc__)
    elif a[0] == "olustur":
        olustur(a[1], a[2] if len(a) > 2 else None)
    elif a[0] == "yayinla":
        yayinla(a[1] if len(a) > 1 else None)
    elif a[0] == "durum":
        durum(a[1] if len(a) > 1 else None)
    elif a[0] == "gecmis":
        gecmis(int(a[1]) if len(a) > 1 else 14)
    elif a[0] == "rapor":
        rapor(int(a[1]) if len(a) > 1 else 7)
    elif a[0] == "baglanti":
        baglanti()
    else:
        print(__doc__)
