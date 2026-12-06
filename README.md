# fransada-hayat-cloud
Instagram content automation
## Günlük ikinci gönderi

[Çalışma talimatı](second-post-instructions.md), mevcut 13.00 Europe/Paris ChatGPT görevi içindir. [Konu arşivi](content-history.json) sabah, akşam ve ikinci gönderileri tek dosyada tutar. `date` gönderi tarihidir; ayrı bir etkinlik tarihi varsa `event_date` kullanılır. `slot` ve `status` yalnızca kanıt varsa yazılır. `taslak`, `onaylı` ve `teslim` birbirinden bağımsız kanıt gerektirir. `teslim` carousel paketinin elde olduğunu veya kullanıcıya aktarıldığını kaydeder.

`scripts/second_post.py` Python 3.9+ ile çalışır. İsteğe bağlı `--history` ve `--date YYYY-MM-DD` seçenekleri alt komuttan önce yazılır. Normal kullanımda arşiv yolu otomatik, tarih Paris yerel tarihidir.

```sh
python3 scripts/second_post.py check --morning-topic "Doğrulanan sabah konusu" --topic "Aday konu"
python3 scripts/second_post.py reserve --morning-topic "Doğrulanan sabah konusu" --topic "Aday konu" --token "Benzersiz çalışma kimliği" > /tmp/second-post-reserved.json
python3 scripts/second_post.py complete --token "Benzersiz çalışma kimliği" --evidence "Doğrulanmış teslim bağlantısı veya kaydı"
```

`reserve` ve `complete` güncellenmiş arşivi standart çıktıya yazar. Her çalıştırmada arşivin son GitHub sürümünü oku ve oluşturulan JSON’u aynı blob SHA’sını kullanarak kaydet. Bu koşullu yazma, aynı tarihte birden fazla çalıştırmanın teslim yetkisini aynı anda almasını engeller. Aktif rezervasyon ve tamamlanmış teslim, tarih için yeni bir gönderiyi durdurur. Kalıcı kayıtlar GitHub’dadır.

`scripts/check_carousel.py DIZIN YERLESIM.json` için Pillow gerekir. Yerleşim kaydında `zip` ve sıralı `pages` alanı bulunur. Her sayfa `file` ve gerçek çizim sınırlarından alınmış `text_boxes` (sol, üst, sağ, alt) alanlarını taşır. İç sayfalar ayrıca gerçekte kullanılan boyuttaki transparan PNG'nin `illustration` dosya adını ve sayfadaki sol üst noktası `illustration_xy` değerini taşır. Üretici ölçüleri render sırasında çıkarmalıdır. Görsel inceleme, renk, çizim kalitesi, konu, doğruluk ve mobil okunabilirliği karşılar.
