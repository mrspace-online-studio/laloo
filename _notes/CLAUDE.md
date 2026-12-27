# Laloo: Claude notları

Bu dosya Claude içindir. `_` ile başlayan klasör GitHub Pages'te yayınlanmaz (repoda .nojekyll yok, olursa bu dosya herkese açılır).
Her oturumda önce bu dosya okunur, sonra sadece ilgili dosyanın ilgili kısmı. İş kararları, fiyatlar, komisyonlar burada yok; onlar claude.ai projesindeki LALOO_PROJE.md'de.

## Kurallar
- Uzay dosyaları GitHub web'den yükler; Claude push yapmaz. Değişiklik = yüklemeye hazır tam dosya.
- SQL repoya konmaz; tek dosya olarak Supabase SQL Editor'e yapıştırılır.
- Kökte geçici/eski kopya dosya bırakılmaz (index_16.html, *.sql silindi, 2 Ekim).
- Her değişiklikte aşağıdaki "Değişiklik günlüğü"ne 1 satır eklenir.

## Dosya haritası
- index.html: Harita (MapLibre + OpenFreeMap, WebGL yoksa OSM). Pinler, filtreler, içme suyu, hikaye pinleri, puan ortalaması, rota (OSRM), arama (Photon), ?i= davet kodu, ?ref= ölçüm, erken üye sayacı. Supabase'e publishable key ile okur; sadece active=not.is.false yerler.
- admin.html: Yönetim paneli (Supabase girişi, admins tablosu). Sekmeler: Rakamlar, Yıldızlı yerler, İşletmeler, Belediyeler, Öneriler, Reddit, Hikayeler, Puanlar, Üyeler, Ayarlar (şehir linki + SVG QR).
- account.html: E-posta linkiyle giriş, işletme/belediye paneli. Erken üyeyi /join/'e yönlendirir. Oturum anahtarı laloo_acc.
- business.html: İşletme kaydı. terms.html: Koşullar.
- stories/index.html: Hikaye formu (ses ile yazma, önizleme, fotoğraf) + dinamik hikaye sayfası (?id=). Canonical'ı statik sayfaya çevirir.
- stories/<slug>-<id6>/ ve /<dil>/: pages.py üretir, elle dokunulmaz.
- rate/index.html: Puanlama (submit_review RPC, 250 m içindeki yerler, ?p=yer id).
- join/index.html: Erken üyelik (member_join RPC, e-posta linki, üye sayfası, davet linki/QR).
- tour/index.html: İki animasyon (?v=stories), ?lang=, ?rec=1. Fontlar tour/fonts, ses tour/audio/<a|b>-<dil>-<sahne>.mp3 (henüz yok).
- hosts/, about/, routes/, <şehir>/, tr/ es/ de/ fr/: pages.py / about_page.py çıktıları, elle dokunulmaz.
- build.py: Gece koşusu. OSM'den en eski 30 şehri günceller (osm_id upsert, silinen nokta active=false), adres bulur (450/koşu, bulamazsa "??"), Reddit tarar, sonra pages.generate çağırır.
- pages.py: Şehir sayfaları (10+ yer), Loo Routes (routes.json), hikaye statik sayfaları, sitemap.xml, llms.txt, cities.json, pages-manifest.json (eski sayfaları silmek için).
- tools/grow/: Büyüme işçisi (update.yml içinde build.py'den önce). run.py sırayla: kuyruktan şehir açar, kuyruğu doldurur, 2-3 günlük tur yazar.
  - cities.py: aday sırası (Wikidata ünlü yer puanı x Wikivoyage okunması, aranan şehir öne), tuvalet kontrolü (kutuda 15, merkezde 4), çakışmayan kutu.
  - tours.py: turu kurar (Wikivoyage metni kaynaklı, tuvalet places tablosundan). render.py: sayfası (tools/route_page.py görünümü). data/: kuyruk, havuz, turlar.
  - gate.py: son kapı. Şehrin adı, ülkesi ve konumu Wikivoyage + Wikidata + OpenStreetMap ile, her durak haritada o noktada aranarak denetlenir. Tur: günde en çok 9 km, duraklar arası 3 km, tuvalet yoldan 300 m. pages.py her üretimde turu yeniden ölçer; geçmeyen sayfaya çıkmaz.
  - Ayar: GROW_CITIES, GROW_TOURS, MAX_CITIES (update.yml). Tek şehir kapatmak: cities tablosunda active=false. Tur kaldırmak: data/tours dosyasını sil.
- about_page.py + about_i18n.json: /about/ 5 dilde.
- backup.py: Haftalık şifreli yedek (tablolar otomatik bulunur).
- .github/workflows/update.yml: Günde 2 koşu, timeout 150 dk. backup.yml: Pazar.
- sw.js, manifest.webmanifest, qrcode.js, ikonlar: PWA ve QR.

## Veritabanı (Supabase)
- Ziyaretçi yazmaları sadece RPC ile: submit_review, member_join, place_reviews, admin_delete_muni vb.
- Herkese açık view'lar: stories_public, reviews_public. Admin kuralı: laloo_is_admin().
- Fotoğraflar: story-photos deposu (pending/place-*.jpg dahil).

## Bilinen durumlar
- Hikaye statik sayfası yok çünkü yayında hikaye yok (2 Ekim). İlk yayından sonraki koşuda çıkmalı; çıkmazsa Actions logunda "stories fetch failed" aranır.
- Claude'un ortamından laloo.org ve Supabase'e erişim yok; repo herkese açık klonlanabiliyor.

## Değişiklik günlüğü
- 09-28: Güvenlik kontrolü, backup.py + backup.yml, içme suyu.
- 09-29: Blok 1 (rate, join, hikaye ses/önizleme/pin, foto zorunlu öneri, belediye silme, şikayet/küfür). laloo_fix2.sql: sayaç bekleyenleri sayar. account.html /join/ yönlendirmesi.
- 10-02: Blok 2a yüklendi (pages.py hikaye sayfaları + llms.txt + cities.json, build.py, admin şehir linki/QR, stories canonical, tour/). Koşu doğrulandı: llms.txt ve cities.json oluştu.
- 10-02: index_16.html ve laloo_blok1.sql repodan silindi. Bu not dosyası eklendi.

- 10-07: Harita yenilendi: yakın yer kartları, Keşfet/Kaydedilen sekmeleri, cihazda kayıt, su filtresi, mobil alt panel ve klavye erişimi; index.html, explore.css, sw.js.

- 10-07: Sol panelde üst alan sadeleştirildi, panel genişletildi, filtreler görünür satırlara alındı; liste alanı büyütüldü ve kısa ekranda tek kaydırma kullanıldı.

- 10-07: Tüm harita işaretleri resmî Phosphor SVG simgeleriyle yenilendi; ortak işaret sistemi, 44px dokunma alanı, seçili/odak/kapalı durumları, işletmeler ve konum noktası; yakın işaretlerde seçilebilir sayılı gruplar, bağımsız detay kutuları; simgeler ana dosyada, lisans dâhil.

- 10-07: Uzay bu oturumda onaylı tasarımın canlıya yüklenmesini istedi; bu yayın için GitHub ana dalının güncellenmesine açık izin verdi.

- 10-07: Mobil panel üçte bir yükseklikte başlar; gerçek tutamaçla sürükleme, kısa panjur geçişi, aramada açılma, klavye/iptal ve ekran değişimine uyum eklendi. Mobil harita merkez etiketi kaldırıldı; masaüstü paneli korunur.

- 10-08: Mr. Space ürün kredisi harita alt alanına 12 dilde ve Hakkında sayfalarına 5 dilde hazırlandı. about_page.py/sözlük de güncellendi. Ayrı inceleme dalı; bu çalışma yayın onayı vermiyor.

- 11-14: Codex: Google doğrulama etiketi, tüm açık sayfalarla otomatik sitemap, dağıtım sonrası IndexNow bildirimi; ayrı dal ve PR, yayın/doğrulama yapılmadı.

- 12-20: Damn Denim sponsorluğu: açılış ekranı (oturumda bir kez, ~2,9 sn, dokununca geçer), üst şerit, listede sponsor kartı (3. yerden sonra, sonra her 20 yerde bir). index.html içinde dd- ile başlayan parçalar + assets/sponsor/. Ayrı dal ve PR; main'e birleştirilmedi.
- 12-20: Damn Denim v2: açılış her girişte, site içi linke tıklayınca 1,5 sn Damn Denim geçiş ekranı (yalnız harita sayfasından; şehir/rota sayfaları pages.py üretir, ona dokunulmadı). Üst şerit kayan yazı (Laloo + Damn Denim, büyük logolar), liste kartı büyük logo + 4 değişen satır.
- 12-20: Şehir, rota ve hikaye sayfalarına geçiş ekranı: pages.py iki şablona assets/sponsor/dd-splash.js eklendi (sayfalar bir sonraki üretimde alır).
- 12-20: Haritadaki erken üye rozeti artık sayı göstermiyor; 12 dilde "2027'de ilk üyelerden ol" çağrısı. Sayaç (member_counter) rozeti gösterip göstermemeye karar vermeye devam ediyor.
- 12-20: Düzeltme: sponsor yazıları lang="en" (Türkçede büyük harf İ olmasın), kartta değişen satırlar artık üst üste binmiyor.
- 12-20: Düzeltme 2: sponsor yazıları kaynakta zaten büyük harf yazıldı, text-transform:uppercase kaldırıldı (Türkçe telefonlarda İ çıkmasın, önbellekten bağımsız).
- 12-20: Açılış animasyonlu (~7,6 sn, yalnız ilk giriş): Laloo logosu zıplar, renkli pinler pıt pıt düşer, yazılar yanlardan gelir; sonra iki denim kapı kapanır, Damn Denim logosu yaklaşarak oturur, satırlar yanlardan. Dokununca geçer; hareket azaltma açıksa eski sade 2,9 sn. Sayfa geçiş ekranı değişmedi.
- 12-20: Açılıştaki renkli pinler kaldırıldı (okyanusa düşüyordu, Uzay istedi).
- 12-25: Heron örnek kartlarında saat düzeltildi (Pzt-Per 10:30-5, Cum-Paz 10:30-5:30): about 5 dilde (about_page.py, sözlük, çıktılar) ve tour/ animasyonu 5 dilde. Yalnız saat yazıları.
- 12-26: Büyüme işçisi eklendi (yeni şehir + 2-3 günlük turlar, koşu başına 2 + 2). update.yml, pages.py (turlar şehir ve rota listelerinde), tools/grow/. Yapay zeka ve anahtar kullanmaz. Yeniler sorulmadan eklenir ama önce gate.py kapısından geçer (Uzay, 26 Aralık 2026).
- 12-26: Yeni tasarım (Uzay'ın seçimi: beyaz zemin, mor #7a1257, turuncu mesafe çizgisi #f07a12, alttaki kayan yazı #3d1245; mavi ve yeşil düğme yok). Ana sayfa index.html + explore.css: harita, en yakın yer kartı, kart yukarı çekilince mesafeye göre liste. Konum izni yoksa telefonun saat dilimindeki şehir açılır. admin.html aynı görünümde, ilk bölüm Gelen kutusu. Öteki bütün sayfaları tools/theme.py yayından hemen önce boyar (indexing-pages.yml) ve assets/laloo-theme.css ekler; şablonlardaki (pages.py, about_page.py, tools/route_page.py, tools/grow/render.py) eski renkler bilerek duruyor. Yeni renk eklerken theme.py'deki COLORS listesine bak.
- 12-26: Konum (Uzay istedi): site açılırken izin hemen sorulur (index.html başındaki geoEarly), cevap gelene kadar harita başka yer göstermez. Ret ya da cevap yoksa saat dilimindeki şehrin merkezi (CENTER) ve "Konumu aç" düğmesi. Sağ alttaki #locate kişiye döner, üstteki "Near me" kalktı. ?at= linkleri sormaz. Harita kaynakları 6 sn sonra "i" düğmesine toplanır (OSM kuralı en az 5 sn), rota sayfalarında assets/laloo-maps.js. "200+ cities" yazısını yayında tools/theme.py cities.json'dan sayar.
- 12-26: Mesafeler mil ya da km (Uzay istedi): assets/laloo-units.js. Sıra: menüdeki km/mi seçimi (localStorage laloo_units), tarayıcı dilindeki bölge, telefonun saat dilimindeki ülke. ABD ft/mi, İngiltere yd/mi, gerisi m/km. Sayfaların HTML'inde km kalır, cihazda çevrilir; tools/theme.py script'i ekler ve 2.304 km gibi sayıları yuvarlar. Yeni sayfada mesafeyi "1.4 km" ya da "320 m" diye yazmak yeterli.
- 12-27: Gizlilik sayfası privacy.html (Uzay onayladı, Meta'nın Instagram adımları bu adresi ister, adı değişmez). Her cümlesi koda göre yazıldı: konum yalnız eklenen ya da listede olmayan puanlanan yerle kaydedilir; rastgele numara yorum, bildirim, hikaye ve üyelikte de durur; dış servisler sayılı. Veri toplayan bir şey değişirse bu sayfa ve menüdeki kısa Gizlilik yazısı (priv_b, 12 dil) aynı PR'da güncellenir.
