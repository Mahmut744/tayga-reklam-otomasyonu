"""Organik (ücretsiz) paylaşım: Facebook sayfası ve Instagram hesabı — Meta Graph API.

  gonderi_paylas(gorsel, metin) : Facebook fotoğraf gönderisi + Instagram gönderisi
  reel_paylas(video, metin)     : Facebook Reels + Instagram Reels

Instagram görselleri herkese açık bir adresten ister. Bunun için görsel önce Facebook sayfasına
"yayınlanmamış" fotoğraf olarak yüklenir ve Meta'nın verdiği adres kullanılır (sayfada görünmez).
Instagram reels videosu doğrudan dosyadan yüklenir (resumable upload).

Gerekli izinler (sistem kullanıcısı tokenı): pages_manage_posts, pages_read_engagement,
pages_show_list, instagram_basic, instagram_content_publish, business_management (+ reklam için ads_management).

DRY_RUN=true iken hiçbir istek gönderilmez, sahte kimlikler döner.
"""
import time
import uuid
from pathlib import Path

import requests

import config


class PaylasimHatasi(Exception):
    pass


def _surum() -> str:
    if config.META_API_VERSION:
        return config.META_API_VERSION
    from facebook_business.api import FacebookAdsApi

    return FacebookAdsApi.API_VERSION


def _url(yol: str) -> str:
    return f"https://graph.facebook.com/{_surum()}/{yol.lstrip('/')}"


def _cevap(r: requests.Response) -> dict:
    try:
        veri = r.json()
    except ValueError:
        raise PaylasimHatasi(f"Meta beklenmeyen yanıt verdi (HTTP {r.status_code}).")
    if r.status_code >= 400 or "error" in veri:
        h = veri.get("error", {})
        mesaj = h.get("error_user_msg") or h.get("message") or str(veri)
        raise PaylasimHatasi(f"Meta hatası: {mesaj}")
    return veri


def _get(yol, token, **params):
    return _cevap(requests.get(_url(yol), params={**params, "access_token": token}, timeout=60))


def _post(yol, token, files=None, **data):
    return _cevap(requests.post(_url(yol), data={**data, "access_token": token}, files=files, timeout=300))


def eksikler() -> list[str]:
    eksik = []
    if not config.META_ACCESS_TOKEN:
        eksik.append("META_ACCESS_TOKEN")
    if not config.META_PAGE_ID:
        eksik.append("META_PAGE_ID")
    if not config.META_INSTAGRAM_USER_ID:
        eksik.append("META_INSTAGRAM_USER_ID")
    return eksik


_sayfa_tokeni_onbellek: str | None = None


def _sayfa_tokeni() -> str:
    """Sayfa adına paylaşım için sayfa tokenı (kullanıcı/sistem tokenından alınır)."""
    global _sayfa_tokeni_onbellek
    if _sayfa_tokeni_onbellek:
        return _sayfa_tokeni_onbellek
    eksik = eksikler()
    if eksik:
        raise PaylasimHatasi(".env dosyasında eksik ayar: " + ", ".join(eksik))
    v = _get(config.META_PAGE_ID, config.META_ACCESS_TOKEN, fields="access_token")
    if not v.get("access_token"):
        raise PaylasimHatasi("Sayfa tokenı alınamadı; tokenın bu sayfaya erişimi ve pages_manage_posts izni olmalı.")
    _sayfa_tokeni_onbellek = v["access_token"]
    return _sayfa_tokeni_onbellek


def _sahte(ad: str) -> str:
    return f"DRYRUN_{ad}_{uuid.uuid4().hex[:8]}"


# ---------------- Facebook ----------------

def fb_foto(gorsel: Path, metin: str, yayinla: bool = True) -> dict:
    tok = _sayfa_tokeni()
    with open(gorsel, "rb") as f:
        v = _post(f"{config.META_PAGE_ID}/photos", tok, files={"source": (gorsel.name, f, "image/jpeg")},
                  message=metin if yayinla else "", published="true" if yayinla else "false")
    return v  # {"id": foto_id, "post_id": ...}


def fb_reel(video: Path, metin: str) -> dict:
    tok = _sayfa_tokeni()
    bas = _post(f"{config.META_PAGE_ID}/video_reels", tok, upload_phase="start")
    video_id, adres = bas["video_id"], bas["upload_url"]
    boyut = video.stat().st_size
    with open(video, "rb") as f:
        r = requests.post(adres, data=f, timeout=600, headers={
            "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(boyut)})
    _cevap(r)
    _post(f"{config.META_PAGE_ID}/video_reels", tok, upload_phase="finish", video_id=video_id,
          video_state="PUBLISHED", description=metin)
    return {"video_id": video_id}


# ---------------- Instagram ----------------

def _ig_bekle(kap_id: str, token: str, sure: int = 600) -> None:
    bitis = time.time() + sure
    while time.time() < bitis:
        d = _get(kap_id, token, fields="status_code,status")
        kod = d.get("status_code")
        if kod == "FINISHED":
            return
        if kod in ("ERROR", "EXPIRED"):
            raise PaylasimHatasi(f"Instagram medyayı işleyemedi: {d.get('status')}")
        time.sleep(8)
    raise PaylasimHatasi("Instagram medyayı işlerken zaman aşımı.")


def _ig_yayinla(kap_id: str, token: str) -> str:
    v = _post(f"{config.META_INSTAGRAM_USER_ID}/media_publish", token, creation_id=kap_id)
    return v["id"]


def ig_gonderi(gorsel: Path, metin: str) -> dict:
    tok = config.META_ACCESS_TOKEN
    # Görseli herkese açık bir adrese koymak için sayfaya yayınlanmamış fotoğraf olarak yükle
    foto = fb_foto(gorsel, "", yayinla=False)
    resimler = _get(foto["id"], _sayfa_tokeni(), fields="images").get("images") or []
    if not resimler:
        raise PaylasimHatasi("Görselin adresi alınamadı.")
    adres = max(resimler, key=lambda r: r.get("width", 0))["source"]
    kap = _post(f"{config.META_INSTAGRAM_USER_ID}/media", tok, image_url=adres, caption=metin)
    _ig_bekle(kap["id"], tok, 120)
    return {"media_id": _ig_yayinla(kap["id"], tok)}


def ig_reel(video: Path, metin: str, kapak_ms: int = 2200) -> dict:
    tok = config.META_ACCESS_TOKEN
    kap = _post(f"{config.META_INSTAGRAM_USER_ID}/media", tok, media_type="REELS", upload_type="resumable",
                caption=metin, share_to_feed="true", thumb_offset=str(kapak_ms))
    boyut = video.stat().st_size
    with open(video, "rb") as f:
        r = requests.post(kap["uri"], data=f, timeout=600, headers={
            "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(boyut)})
    _cevap(r)
    _ig_bekle(kap["id"], tok)
    return {"media_id": _ig_yayinla(kap["id"], tok)}


# ---------------- dışa açık ----------------

def gonderi_paylas(gorsel: Path, metin: str) -> dict:
    if config.DRY_RUN:
        return {"dry_run": True, "facebook": {"post_id": _sahte("FB")}, "instagram": {"media_id": _sahte("IG")}}
    sonuc: dict = {"dry_run": False}
    sonuc["facebook"] = fb_foto(gorsel, metin)
    sonuc["instagram"] = ig_gonderi(gorsel, metin)
    return sonuc


def reel_paylas(video: Path, metin: str) -> dict:
    if config.DRY_RUN:
        return {"dry_run": True, "facebook": {"video_id": _sahte("FBR")}, "instagram": {"media_id": _sahte("IGR")}}
    sonuc: dict = {"dry_run": False}
    sonuc["facebook"] = fb_reel(video, metin)
    sonuc["instagram"] = ig_reel(video, metin)
    return sonuc


def baglanti_testi() -> dict:
    """Token, sayfa ve Instagram hesabına erişimi kontrol eder (hiçbir şey paylaşmaz)."""
    tok = config.META_ACCESS_TOKEN
    sayfa = _get(config.META_PAGE_ID, tok, fields="name")
    ig = _get(config.META_INSTAGRAM_USER_ID, tok, fields="username")
    _sayfa_tokeni()
    return {"sayfa": sayfa.get("name"), "instagram": ig.get("username")}
