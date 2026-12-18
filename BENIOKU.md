# Meta Reklam Otomasyonu

Ürün listenizden (urunler.csv) **otomatik reklam kreatifi** (metin + 1080x1080 görsel) üretir. Bunları bir panelde düzenleyip **tek tıkla** Facebook/Instagram'da yayınlamanızı sağlar.

```
urunler.csv ─► Üret (Claude metni + görsel) ─► Taslak (düzenle)
           ─► Meta'ya gönder (DURAKLATILMIŞ, harcama yok) ─► Aktif Et ─► Yayında / Durdur / Performans
```

## 0. Günlük akış (panel yerine)

Her gün 12:00'de Claude masaüstü uygulamasındaki zamanlanmış görev ("Tayga günlük reels + gönderi")
1 reel + 1 gönderi hazırlar ve size gösterir. "Onayla" derseniz ikisi Facebook sayfası ve Instagram'da
paylaşılır ve ayrıca reklam olarak açılır (her biri günlük `GUNLUK_REKLAM_BUTCESI_TL`, `REKLAM_SURE_GUN` gün sonra kendiliğinden biter).

    python gunluk.py olustur gunluk\2026-12-12\icerik.json 2026-12-12
    python gunluk.py yayinla 2026-12-12
    python gunluk.py durum | gecmis | rapor | baglanti

Gerçek yayın için `.env` (bu dosyayı kendiniz doldurun, kimseyle paylaşmayın):
`DRY_RUN=false`, `META_ACCESS_TOKEN` (sistem kullanıcısı tokenı: pages_manage_posts, pages_read_engagement,
pages_show_list, instagram_basic, instagram_content_publish, ads_management, business_management),
`META_PAGE_ID`, `META_INSTAGRAM_USER_ID`, `META_AD_ACCOUNT_ID`. Kontrol: `python gunluk.py baglanti`.
Görev, uygulama açık ve bilgisayar uyanıkken çalışır.

## 1. Kurulum

```powershell
pip install -r requirements.txt
```

`.env` dosyası hazır gelir: **test modunda** (`DRY_RUN=true`) ve **şablon metinle** (`METIN_URETICI=sablon`) çalışır. Test modunda Meta'ya hiçbir istek gitmez.

## 2. Paneli çalıştırma

```powershell
python app.py
```

Ardından tarayıcıda http://127.0.0.1:5000 adresini açın.

## 3. Ürünleri ekleme: `urunler.csv`

| Sütun | Açıklama |
|---|---|
| kod | Benzersiz ürün kodu |
| urun_adi, aciklama | Metin üretimi için kullanılır |
| fiyat, eski_fiyat | eski_fiyat doluysa görselde üstü çizili gösterilir |
| gorsel | Ürün fotoğrafı yolu, ör. `urun_gorselleri/sabun.jpg`. Boşsa sade bir zemin kullanılır |
| link | Reklamın gideceği ürün sayfası |
| gunluk_butce_tl | Reklam setinin günlük bütçesi |
| yas_min, yas_max | Hedef yaş aralığı |

Ürün fotoğraflarını `urun_gorselleri/` klasörüne koyun. Beyaz veya sade arka planlı, kare ya da dikey fotoğraflar en iyi sonucu verir.

## 4. Claude ile reklam metni

1. https://platform.claude.com adresinden bir API anahtarı alın.
2. `.env` dosyasında `METIN_URETICI=claude` ve `ANTHROPIC_API_KEY=...` ayarlarını yapın.
3. Paneldeki "Ek istek" kutusuyla yönlendirme yapabilirsiniz, ör. "anneler günü vurgusu".

Model `claude-opus-5-5`'tir; `.env` içindeki `CLAUDE_MODEL` ile değiştirebilirsiniz. Model isteği reddederse, sunucu tarafında uygun bir yedek modelle otomatik yeniden denenir (`fallbacks="default"`).

## 4b. Reklam videosu

Taslak kartındaki **🎬 Video üret** butonu yaklaşık 15 saniyede bir video hazırlar:

- **Biçim:** 12 saniye, dikey 1080x1920 MP4. Reels, Stories ve akış için uygundur.
- **Akış:** Fotoğraflar yavaşça yakınlaşır, slogan bandı kayarak girer, fiyat rozeti zıplayarak belirir. Son 4 saniyede marka renginde bir kapanış kartı gelir: ürün adı, fiyat ve nabız gibi atan bir buton.
- **Birden fazla fotoğraf:** `gorsel` sütununa `;` ile ayırarak yazın, ör. `urun_gorselleri/a.jpg;urun_gorselleri/b.jpg`. Fotoğraflar geçişle sırayla gösterilir (en fazla 4).
- **Müzik (isteğe bağlı):** `.env` içinde `VIDEO_MUZIK=muzik/dosya.mp3` ayarını yapın. Yalnızca **telifsiz** veya lisanslı müzik kullanın, yoksa Meta reklamı reddedebilir.
- **Reklam türü:** Video üretilince "Video" otomatik seçilir. Formdan tekrar "Görsel"e dönebilirsiniz.
- **Gönderim:** Meta'ya gönderirken video yüklenir ve Meta'nın işlemesi beklenir (genelde 1 dakikadan kısa sürer). Videonun 4,5. saniyesinden alınan kare, kapak resmi olarak kullanılır.

## 4c. Hizmet reklamları (fiyatsız): kurumsal tasarım

CSV'de `fiyat` boş bırakılan satırlar için ürün tasarımı yerine kurumsal hizmet tasarımı kullanılır:

- **Kare görsel** (`hizmet_gorsel.py`): Koyu zemin üzerinde logo kartı, kanca başlığı ve 3 fayda maddesi yer alır. Altta beyaz şeritte telefon ve buton bulunur.
- **Video** (`hizmet_video.py`, 15 sn, dikey): 4 sahneden oluşur.
  1. Kanca
  2. Hizmet ve 3 fayda kartı
  3. "Neden …?" ve sayarak artan rakamlar
  4. Beyaz perde ile kapanış: logo, slogan, buton, telefon, web adresi
- **Paneldeki alanlar:** "Kanca" ve "Faydalar" (her satıra bir tane) paneldeki taslak formundan düzenlenir.
- **Marka ayarları** (`.env`):

| Ayar | Görevi |
|---|---|
| `MARKA_RENGI` | Vurgu rengi |
| `MARKA_KOYU` | Zemin rengi |
| `LOGO_DOSYASI` | Logo dosyasının yolu |
| `ISLETME_TELEFON`, `WEB_ADRESI` | Kapanışta ve alt şeritte gösterilen iletişim bilgileri |
| `GUVEN_MADDELERI` | "Neden …?" sahnesindeki rakamlar, biçim: `20+\|yıllık deneyim;13\|ilde hizmet` |

Logo şeffaf zeminli PNG olmalı; ne kadar büyük olursa video o kadar net olur. Ortak tasarım parçaları (font, renk, ikon, logo kartı) `tasarim.py` dosyasındadır.

## 5. Meta'ya bağlanma (gerçek yayın)

1. **business.facebook.com** üzerinde reklam hesabınız ve Facebook sayfanız aynı Business Manager'da olmalı.
2. **developers.facebook.com** üzerinde *Uygulama Oluştur* → türü **Business** seçin → **Marketing API** ürününü ekleyin.
3. Business Manager → *Ayarlar → Kullanıcılar → Sistem Kullanıcıları* → yeni bir sistem kullanıcısı (Admin) oluşturun.
   - *Varlık Ata*: reklam hesabını (Reklamları yönet) ve sayfayı atayın.
   - *Token Oluştur*: uygulamanızı seçin ve şu izinleri verin: `ads_management`, `ads_read`, `business_management`, `pages_read_engagement`, `pages_show_list`. Süresi dolmayan token oluşur.
4. `.env` dosyasını doldurun:
   - `META_ACCESS_TOKEN`: oluşturduğunuz token
   - `META_AD_ACCOUNT_ID`: Reklam Yöneticisi URL'sindeki `act=` değeri
   - `META_PAGE_ID`: sayfanın *Hakkında → Sayfa Şeffaflığı* bölümündeki kimlik
   - (isteğe bağlı) `META_INSTAGRAM_USER_ID`
5. Önce `DRY_RUN=true` ile deneyin ve taslakta "gonderilecek_veri" bölümünü kontrol edin. Sonra `DRY_RUN=false` yapıp paneli yeniden başlatın.

## Güvenlik önlemleri

- **Meta'ya gönder** kampanyayı, reklam setini ve reklamı **DURAKLATILMIŞ** olarak oluşturur. Bu aşamada para harcanmaz; Reklam Yöneticisi'nden de kontrol edebilirsiniz.
- Harcama yalnızca **Aktif Et** butonuyla ve onay penceresinden sonra başlar.
- Panel sadece bu bilgisayardan erişilebilir (127.0.0.1).
- `.env` dosyasını (token içerir) kimseyle paylaşmayın.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `app.py` | Web paneli |
| `kreatif.py` | Metin (Claude/şablon) ve görsel üretimi |
| `video.py` | Dikey reklam videosu üretimi |
| `meta_ads.py` | Meta Marketing API: yükleme, oluşturma, aktif etme/durdurma, performans |
| `veri.py` | CSV ve taslak (JSON) okuma/yazma |
| `config.py` | `.env` ayarları |
| `taslaklar/` | Üretilen taslaklar (her biri ayrı klasör) |

## Varsayılan reklam ayarları

`meta_ads.py` içindeki `_parametreler` fonksiyonunda tanımlıdır:

- Amaç: **Trafik** (`OUTCOME_TRAFFIC`), optimizasyon: link tıklaması
- Hedefleme: ülke + yaş aralığı (Advantage+ kitle kapalı), yerleşimler otomatik
- Satış/dönüşüm kampanyası (`OUTCOME_SALES`) için Meta Pixel gerekir; istenirse eklenebilir.

## 4d. Tayga Instagram tarzı (varsayılan)

`.env` içinde `TASARIM_STILI=tayga` iken hizmet reklamları @taygaturkey hesabındaki tarzda üretilir
(`tayga_stil.py`). Önceki koyu, sahneli şablona dönmek için `TASARIM_STILI=kurumsal` yazın.

- **Gönderi (1080x1350, 4:5):** kırmızı→antrasit zemin, dev silik "TAYGA" yazısı, sağ üstte rozet,
  beyaz panelde hizmet adı + "Sorunuz mu var?" + kırmızı buton, kırmızı kutuda 3 madde, siyah şeritte adres.
  `gorsel` sütununa fotoğraf verilirse üst bölgede kanca yazısı yerine fotoğraf kullanılır.
- **Reel (9:16):** köşe rozeti, alt bant, konturlu altyazılar, WhatsApp hapı, kapanış kartı.
  Adında "personel" geçen hizmetlerde ülke seçici (`PERSONEL_ULKELERI`) çıkar.
- **Kendi çekiminiz:** `urunler.csv`'deki `cekim` sütununa dikey bir video yolu yazın
  (ör. `cekimler/muzaffer_bey.mp4`). Reel o videonun üstüne kurulur, videonun sesi korunur,
  konuşan kişinin alt bandı `KONUSMACI_ADI` / `KONUSMACI_UNVAN` ile yazılır ve sonuna 3.5 sn kapanış kartı eklenir
  (en fazla 60 sn kullanılır).
- İlgili ayarlar: `ADRES`, `ADRES_DETAY`, `WHATSAPP`, `PERSONEL_ULKELERI`, `KONUSMACI_ADI`, `KONUSMACI_UNVAN`.
