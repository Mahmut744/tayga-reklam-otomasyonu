"""Meta Marketing API katmanı.

Yayın akışı (hepsi DURAKLATILMIŞ / PAUSED oluşturulur, para harcanmaz):
    görsel yükle -> kampanya -> reklam seti -> kreatif -> reklam
Ardından panelden "Aktif Et" ile üçü birden ACTIVE yapılır.

DRY_RUN=true iken Meta'ya hiçbir istek gitmez; gönderilecek veriler taslağa kaydedilir.
"""
import uuid

import config
import veri

_api_hazir = False


class MetaHatasi(Exception):
    pass


def _api():
    global _api_hazir
    if _api_hazir:
        return
    eksik = config.meta_eksikler()
    if eksik:
        raise MetaHatasi(".env dosyasında eksik ayar: " + ", ".join(eksik))
    from facebook_business.api import FacebookAdsApi

    FacebookAdsApi.init(access_token=config.META_ACCESS_TOKEN, api_version=config.META_API_VERSION)
    _api_hazir = True


def _meta_hatasini_cevir(hata) -> MetaHatasi:
    try:
        mesaj = hata.api_error_message() or str(hata)
        kullanici = hata.body().get("error", {}).get("error_user_msg") if isinstance(hata.body(), dict) else None
        if kullanici:
            mesaj = f"{mesaj} — {kullanici}"
    except Exception:  # noqa: BLE001
        mesaj = str(hata)
    return MetaHatasi(f"Meta hatası: {mesaj}")


def _parametreler(taslak: dict, image_hash: str, video_id: str | None = None) -> dict:
    """video_id verilirse video reklam (image_hash kapak resmi olur), yoksa görsel reklam."""
    m = taslak["metin"]
    ad = f"{taslak['urun_adi']} | {taslak['id']}"
    ozel = (taslak.get("ozel_kategori") or "").strip().upper()
    geo: dict = {"countries": [config.HEDEF_ULKE]}
    konum = (taslak.get("konum") or "").strip()
    if konum:
        try:
            enlem, boylam, km = (float(x) for x in konum.split(","))
        except ValueError as e:
            raise MetaHatasi(f"'konum' biçimi hatalı ({konum}); doğru biçim: enlem,boylam,yarıçap_km") from e
        if ozel:
            km = max(km, 25)  # özel kategorilerde en küçük yarıçap ~15 mil
        geo = {"custom_locations": [{"latitude": enlem, "longitude": boylam, "radius": km, "distance_unit": "kilometer"}]}
    targeting = {
        "geo_locations": geo,
        # Özel kategorilerde (iş ilanı vb.) Meta yaş daraltmaya izin vermez: 18-65 zorunlu
        "age_min": 18 if ozel else int(taslak["yas_min"]),
        "age_max": 65 if ozel else int(taslak["yas_max"]),
        # 0: yaş/konum ayarlarımız kesin sınır olsun (Advantage+ kitle kapalı)
        "targeting_automation": {"advantage_audience": 0},
    }
    cta = {"type": m["cta"], "value": {"link": taslak["link"]}}
    story: dict = {"page_id": config.META_PAGE_ID}
    if video_id:
        story["video_data"] = {
            "video_id": video_id,
            "image_hash": image_hash,
            "message": m["ana_metin"],
            "title": m["baslik"],
            "link_description": m["aciklama"],
            "call_to_action": cta,
        }
    else:
        story["link_data"] = {
            "image_hash": image_hash,
            "link": taslak["link"],
            "message": m["ana_metin"],
            "name": m["baslik"],
            "description": m["aciklama"],
            "call_to_action": cta,
        }
    if config.META_INSTAGRAM_USER_ID:
        story["instagram_user_id"] = config.META_INSTAGRAM_USER_ID

    kampanya = {
        "name": ad,
        "objective": "OUTCOME_TRAFFIC",
        "status": "PAUSED",
        "special_ad_categories": [ozel] if ozel else [],
        # Bütçe reklam setinde olduğu için kampanya düzeyinde bütçe paylaşımı kapalı
        "is_adset_budget_sharing_enabled": False,
    }
    if ozel:
        kampanya["special_ad_category_country"] = [config.HEDEF_ULKE]

    sure_gun = int(taslak.get("reklam_sure_gun") or 0)
    bitis = {}
    if sure_gun > 0:  # günlük içerik reklamları belirli gün sonra kendiliğinden biter
        from datetime import datetime, timedelta, timezone

        bitis = {"end_time": (datetime.now(timezone.utc) + timedelta(days=sure_gun)).strftime("%Y-%m-%dT%H:%M:%S+0000")}

    return {
        "kampanya": kampanya,
        "reklam_seti": {
            **bitis,
            "name": ad,
            # Meta bütçeyi hesabın para biriminin en küçük biriminde ister (TL -> kuruş)
            "daily_budget": int(round(float(taslak["gunluk_butce_tl"]) * 100)),
            "billing_event": "IMPRESSIONS",
            "optimization_goal": "LINK_CLICKS",
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
            "targeting": targeting,
            "status": "PAUSED",
        },
        "kreatif": {"name": ad, "object_story_spec": story},
        "reklam": {"name": ad, "status": "PAUSED"},
    }


def yayina_hazirla(taslak: dict) -> dict:
    """Taslağı Meta'da DURAKLATILMIŞ olarak oluşturur ve kimlikleri taslağa yazar."""
    if taslak.get("meta", {}).get("reklam_id"):
        raise MetaHatasi("Bu taslak zaten Meta'ya gönderilmiş.")
    if not taslak.get("link"):
        raise MetaHatasi("Ürünün linki boş; urunler.csv dosyasında 'link' sütununu doldurun.")

    video_mu = taslak.get("format") == "video"
    if video_mu:
        video_dosyasi = veri.video_yolu(taslak["id"])
        gorsel = veri.kapak_yolu(taslak["id"])
        if not video_dosyasi.exists() or not gorsel.exists():
            raise MetaHatasi("Video bulunamadı; önce 'Video üret' butonuna basın.")
    else:
        gorsel = veri.gorsel_yolu(taslak["id"])

    if config.DRY_RUN:
        sahte = lambda: "DRYRUN_" + uuid.uuid4().hex[:8]  # noqa: E731
        taslak["meta"] = {
            "kampanya_id": sahte(),
            "reklam_seti_id": sahte(),
            "kreatif_id": sahte(),
            "reklam_id": sahte(),
            "dry_run": True,
            "gonderilecek_veri": _parametreler(taslak, "DRYRUN_HASH", "DRYRUN_VIDEO" if video_mu else None),
        }
        taslak["durum"] = "meta_hazir"
        veri.taslak_kaydet(taslak)
        return taslak

    _api()
    from facebook_business.adobjects.adaccount import AdAccount
    from facebook_business.adobjects.adimage import AdImage
    from facebook_business.adobjects.advideo import AdVideo
    from facebook_business.exceptions import FacebookRequestError

    hesap = AdAccount(config.META_AD_ACCOUNT_ID)
    olusan: dict = {}
    video_id = None
    try:
        resim = AdImage(parent_id=config.META_AD_ACCOUNT_ID)
        resim[AdImage.Field.filename] = str(gorsel)
        resim.remote_create()
        image_hash = resim[AdImage.Field.hash]

        if video_mu:
            vid = AdVideo(parent_id=config.META_AD_ACCOUNT_ID)
            vid[AdVideo.Field.filepath] = str(video_dosyasi)
            vid.remote_create()
            video_id = vid["id"]
            olusan["video_id"] = video_id
            # Meta videoyu işleyene kadar reklamda kullanılamaz (genelde 1 dakikadan kısa)
            try:
                vid.waitUntilEncodingReady(interval=10, timeout=600)
            except Exception as e:  # noqa: BLE001
                raise MetaHatasi(f"Video Meta'da işlenemedi veya zaman aşımı: {e}") from e

        p = _parametreler(taslak, image_hash, video_id)
        kampanya = hesap.create_campaign(params=p["kampanya"])
        olusan["kampanya_id"] = kampanya["id"]

        p["reklam_seti"]["campaign_id"] = kampanya["id"]
        reklam_seti = hesap.create_ad_set(params=p["reklam_seti"])
        olusan["reklam_seti_id"] = reklam_seti["id"]

        kreatif = hesap.create_ad_creative(params=p["kreatif"])
        olusan["kreatif_id"] = kreatif["id"]

        p["reklam"]["adset_id"] = reklam_seti["id"]
        p["reklam"]["creative"] = {"creative_id": kreatif["id"]}
        reklam = hesap.create_ad(params=p["reklam"])
        olusan["reklam_id"] = reklam["id"]
    except (FacebookRequestError, MetaHatasi) as e:
        hata = _meta_hatasini_cevir(e) if isinstance(e, FacebookRequestError) else e
        # Yarım kalanları kaydet ki panelden görülebilsin; hepsi PAUSED olduğu için harcama yok
        taslak["meta"] = {**olusan, "yarim_kaldi": True}
        taslak["durum"] = "hata"
        taslak["hata"] = str(hata)
        veri.taslak_kaydet(taslak)
        raise hata from e

    taslak["meta"] = {**olusan, "image_hash": image_hash, "dry_run": False}
    taslak["durum"] = "meta_hazir"
    taslak.pop("hata", None)
    veri.taslak_kaydet(taslak)
    return taslak


def durum_degistir(taslak: dict, aktif: bool) -> dict:
    """Kampanya, reklam seti ve reklamı birlikte ACTIVE veya PAUSED yapar."""
    meta = taslak.get("meta") or {}
    if not meta.get("reklam_id") or meta.get("yarim_kaldi"):
        raise MetaHatasi("Önce taslağı Meta'ya eksiksiz gönderin.")
    yeni = "ACTIVE" if aktif else "PAUSED"

    if not meta.get("dry_run"):
        _api()
        from facebook_business.adobjects.ad import Ad
        from facebook_business.adobjects.adset import AdSet
        from facebook_business.adobjects.campaign import Campaign
        from facebook_business.exceptions import FacebookRequestError

        nesneler = [Campaign(meta["kampanya_id"]), AdSet(meta["reklam_seti_id"]), Ad(meta["reklam_id"])]
        if not aktif:  # durdururken önce reklamı durdur
            nesneler.reverse()
        try:
            for n in nesneler:
                n.api_update(params={"status": yeni})
        except FacebookRequestError as e:
            raise _meta_hatasini_cevir(e) from e

    taslak["durum"] = "yayinda" if aktif else "durduruldu"
    veri.taslak_kaydet(taslak)
    return taslak


def performans(taslak: dict) -> dict | None:
    """Reklamın son 7 günlük temel metriklerini getirir."""
    meta = taslak.get("meta") or {}
    if not meta.get("reklam_id") or meta.get("dry_run"):
        return None
    _api()
    from facebook_business.adobjects.ad import Ad
    from facebook_business.exceptions import FacebookRequestError

    try:
        sonuc = Ad(meta["reklam_id"]).get_insights(
            fields=["spend", "impressions", "clicks", "ctr", "cpc"],
            params={"date_preset": "last_7d"},
        )
    except FacebookRequestError as e:
        raise _meta_hatasini_cevir(e) from e
    return dict(sonuc[0]) if sonuc else {}
