"""Reklam paneli: http://127.0.0.1:5000

Çalıştırma:  python app.py
"""
from flask import Flask, abort, flash, redirect, render_template, request, send_file, url_for

import config
import kreatif
import meta_ads
import veri
import video

app = Flask(__name__)
app.secret_key = "yerel-panel"  # sadece flash mesajları için; panel yalnızca bu bilgisayardan açılır


def _taslak_veya_404(taslak_id: str) -> dict:
    taslak = veri.taslak_oku(taslak_id)
    if taslak is None:
        abort(404)
    return taslak


@app.get("/")
def anasayfa():
    taslaklar = veri.taslaklari_listele()
    for t in taslaklar:
        t["video_var"] = veri.video_yolu(t["id"]).exists()
    return render_template(
        "index.html",
        urunler=veri.urunleri_oku(),
        taslaklar=taslaklar,
        dry_run=config.DRY_RUN,
        meta_eksik=config.meta_eksikler(),
        metin_uretici=config.METIN_URETICI,
        cta_etiket=kreatif.CTA_ETIKET,
    )


@app.post("/uret/<kod>")
def uret(kod):
    urun = veri.urun_bul(kod)
    if urun is None:
        abort(404)
    try:
        taslak = kreatif.taslak_olustur(urun, request.form.get("ek_talimat", "").strip())
        flash(f"{urun.urun_adi} için taslak hazır: {taslak['id']}", "ok")
    except Exception as e:  # noqa: BLE001
        flash(f"{urun.urun_adi}: kreatif üretilemedi — {e}", "hata")
    return redirect(url_for("anasayfa"))


@app.post("/uret-hepsi")
def uret_hepsi():
    for urun in veri.urunleri_oku():
        try:
            kreatif.taslak_olustur(urun)
        except Exception as e:  # noqa: BLE001
            flash(f"{urun.urun_adi}: {e}", "hata")
    flash("Tüm ürünler için taslaklar üretildi.", "ok")
    return redirect(url_for("anasayfa"))


@app.get("/gorsel/<taslak_id>")
def gorsel(taslak_id):
    yol = veri.gorsel_yolu(taslak_id)
    if not yol.exists():
        abort(404)
    return send_file(yol, mimetype="image/jpeg", max_age=0)


@app.get("/video/<taslak_id>")
def video_dosyasi(taslak_id):
    yol = veri.video_yolu(taslak_id)
    if not yol.exists():
        abort(404)
    return send_file(yol, mimetype="video/mp4", max_age=0, conditional=True)


@app.post("/taslak/<taslak_id>/video")
def video_uret(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    if taslak["durum"] != "taslak":
        flash("Meta'ya gönderilmiş taslağın videosu değiştirilemez.", "hata")
        return redirect(url_for("anasayfa"))
    try:
        video.taslak_videosu_uret(taslak)
        taslak["format"] = "video"
        veri.taslak_kaydet(taslak)
        flash("Video hazır. Reklam türü 'Video' olarak seçildi.", "ok")
    except Exception as e:  # noqa: BLE001
        flash(f"Video üretilemedi — {e}", "hata")
    return redirect(url_for("anasayfa") + f"#{taslak_id}")


@app.post("/taslak/<taslak_id>/kaydet")
def kaydet(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    if taslak["durum"] != "taslak":
        flash("Meta'ya gönderilmiş taslak düzenlenemez.", "hata")
        return redirect(url_for("anasayfa"))
    f = request.form
    gorsel_alanlar = ("gorsel_yazi", "cta", "kanca", "maddeler")
    eski = {k: taslak["metin"].get(k) for k in gorsel_alanlar}
    for alan in ("ana_metin", "baslik", "aciklama", "gorsel_yazi", "kanca"):
        if alan in f:
            taslak["metin"][alan] = f[alan].strip()
    if "maddeler" in f:
        taslak["metin"]["maddeler"] = [s.strip() for s in f["maddeler"].splitlines() if s.strip()][:3]
    if f.get("cta") in kreatif.CTA_SECENEKLERI:
        taslak["metin"]["cta"] = f["cta"]
    gorsel_degisti = any(taslak["metin"].get(k) != eski[k] for k in gorsel_alanlar)
    try:
        taslak["gunluk_butce_tl"] = max(1.0, float(f.get("gunluk_butce_tl", taslak["gunluk_butce_tl"])))
    except ValueError:
        flash("Bütçe sayı olmalı.", "hata")

    video_var = veri.video_yolu(taslak_id).exists()
    if f.get("format") == "video" and video_var:
        taslak["format"] = "video"
    elif f.get("format") == "gorsel":
        taslak["format"] = "gorsel"

    if gorsel_degisti:
        kreatif.taslak_gorselini_yenile(taslak)
    if video_var and gorsel_degisti:
        # videodaki yazılar eskidi: eski videoyu sil, yeniden üretilsin
        veri.video_yolu(taslak_id).unlink(missing_ok=True)
        veri.kapak_yolu(taslak_id).unlink(missing_ok=True)
        if taslak.get("format") == "video":
            taslak["format"] = "gorsel"
        flash("Videodaki yazılar değişti; videoyu yeniden üretin.", "hata")
    veri.taslak_kaydet(taslak)
    flash("Değişiklikler kaydedildi.", "ok")
    return redirect(url_for("anasayfa") + f"#{taslak_id}")


@app.post("/taslak/<taslak_id>/yayinla")
def yayinla(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    try:
        meta_ads.yayina_hazirla(taslak)
        ek = " (TEST MODU — Meta'ya gönderilmedi)" if config.DRY_RUN else ""
        flash(f"Reklam Meta'da DURAKLATILMIŞ olarak oluşturuldu{ek}. Kontrol edip 'Aktif Et' deyin.", "ok")
    except meta_ads.MetaHatasi as e:
        flash(str(e), "hata")
    return redirect(url_for("anasayfa"))


@app.post("/taslak/<taslak_id>/aktif")
def aktif(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    try:
        meta_ads.durum_degistir(taslak, aktif=True)
        flash("Reklam yayında. Meta incelemesinden sonra gösterilmeye başlar.", "ok")
    except meta_ads.MetaHatasi as e:
        flash(str(e), "hata")
    return redirect(url_for("anasayfa"))


@app.post("/taslak/<taslak_id>/durdur")
def durdur(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    try:
        meta_ads.durum_degistir(taslak, aktif=False)
        flash("Reklam durduruldu.", "ok")
    except meta_ads.MetaHatasi as e:
        flash(str(e), "hata")
    return redirect(url_for("anasayfa"))


@app.post("/taslak/<taslak_id>/sil")
def sil(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    if taslak["durum"] != "taslak":
        flash("Meta'ya gönderilmiş taslak silinemez (önce Meta'da silin).", "hata")
        return redirect(url_for("anasayfa"))
    klasor = veri.gorsel_yolu(taslak_id).parent
    for dosya in klasor.iterdir():
        dosya.unlink()
    klasor.rmdir()
    flash("Taslak silindi.", "ok")
    return redirect(url_for("anasayfa"))


@app.get("/taslak/<taslak_id>/performans")
def performans(taslak_id):
    taslak = _taslak_veya_404(taslak_id)
    try:
        veriler = meta_ads.performans(taslak)
    except meta_ads.MetaHatasi as e:
        flash(str(e), "hata")
        return redirect(url_for("anasayfa"))
    if veriler is None:
        flash("Performans verisi yok (test modu ya da henüz gönderilmedi).", "hata")
    elif not veriler:
        flash("Son 7 günde gösterim yok.", "ok")
    else:
        flash(
            f"Son 7 gün — Harcama: {veriler.get('spend', 0)} TL · Gösterim: {veriler.get('impressions', 0)} · "
            f"Tıklama: {veriler.get('clicks', 0)} · CTR: %{float(veriler.get('ctr', 0)):.2f} · "
            f"TBM: {veriler.get('cpc', '-')} TL",
            "ok",
        )
    return redirect(url_for("anasayfa"))


if __name__ == "__main__":
    # Sadece bu bilgisayardan erişilir (127.0.0.1)
    app.run(host="127.0.0.1", port=5000, debug=False)
