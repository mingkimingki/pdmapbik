# Peta Peringatan Dini Cuaca Biak–Supiori

Peta interaktif peringatan dini cuaca untuk Kabupaten Biak Numfor dan Supiori. Berjalan di komputer lokal.

## Menjalankan

Perlu Python 3.10 atau lebih baru dan pustaka `requests`. Pengambilan data dan gambar peta memerlukan internet. Jika internet terputus, panel peringatan tetap tampil dengan data terakhir.

Di komputer ini peta berjalan sebagai layanan `pdmapbik` yang menyala sendiri saat komputer hidup. Buka <http://localhost:8010>. Data diambil tiap 5 menit.

| Keperluan | Perintah |
|---|---|
| Melihat keadaan | `systemctl --user status pdmapbik` |
| Melihat log | `journalctl --user -u pdmapbik -f` |
| Memulai ulang, setelah `ambil_pd.py` atau `jalankan.py` diubah | `systemctl --user restart pdmapbik` |
| Menghentikan sementara | `systemctl --user stop pdmapbik` |
| Tidak menyala otomatis lagi | `systemctl --user disable --now pdmapbik` |

Berkas layanannya `~/.config/systemd/user/pdmapbik.service`. Setelah `web/index.html` diubah, cukup muat ulang halaman.

Di komputer lain, atau saat layanan dihentikan, jalankan `python3 jalankan.py` dan berhenti dengan Ctrl+C.

## Mengaktifkan teks Stamet Biak

1. Salin `.env.contoh` menjadi `.env`.
2. Isi alamat server, akun, dan kata sandi FTP.
3. Tunggu pengambilan berikutnya, paling lama 5 menit.

Tanpa `.env`, peta tetap menampilkan data BMKG. Jangan membagikan berkas `.env`.

Teks stasiun harus tersusun seperti ini:

- Baris 1 dan 2: waktu mulai dan berakhir dalam **UTC**, ditulis `dd-mm-yyyy HH:MM`.
- Sisanya: isi peringatan. Distrik sebelum kata "meluas" dianggap berpotensi terdampak, dan distrik sesudahnya dapat terdampak jika cuaca meluas.
- Berkas kosong berarti tidak ada peringatan. Jika peringatan sebelumnya masih berlaku, peringatan itu baru dihapus setelah berkasnya dua kali berturut-turut terbaca kosong, karena berkas bisa saja sedang diunggah.

Ejaan lain untuk nama distrik, misalnya "Poru" untuk Poiru, bisa ditambahkan di `EJAAN` dalam `ambil_pd.py`.

## Membaca peta

- **Kotak status (atas panel):** peringatan yang berlaku dari tiap sumber, waktu berakhirnya, dan sisa waktunya. Sisa waktu dibulatkan ke atas dalam menit.
- **Dua sumber peringatan:** keduanya dari BMKG, tetapi diterbitkan terpisah. "BMKG" untuk tingkat Provinsi Papua, "Stamet Biak" dari Stasiun Meteorologi Biak. Waktu dan distriknya bisa berbeda.
- **Area berwarna:** poligon dari BMKG, diwarnai menurut tingkat keparahan.
- **Titik merah:** distrik yang disebut dalam peringatan yang masih berlaku.
- **Lingkaran putus-putus:** distrik yang dapat terdampak jika cuaca meluas.
- **Arsiran biru:** distrik yang menurut Stamet Biak berpotensi terdampak. Garis tepi biru putus-putus berarti cuaca dapat meluas ke distrik itu. Yang digambar adalah seluruh wilayah distrik, bukan batas hujan.
- **Kedua sumber bertumpuk:** arsiran biru tampil di atas warna BMKG. Klik wilayahnya untuk membaca keduanya. Tepinya bisa sedikit berbeda karena BMKG dan BPS memakai garis batas masing-masing.
- **Peringatan BMKG:** hanya satu kartu, yaitu yang terakhir berlaku. Peringatan yang belum mulai ditulis di baris "Berikutnya". Jika tidak ada yang berlaku, peringatan terakhir tampil sebagai "Sudah berakhir" selama 24 jam, hanya di panel. "Tidak lagi ada di daftar BMKG" berarti BMKG menghapusnya sebelum waktunya habis, jadi mungkin dicabut.
- **Teks berjalan:** merangkum peringatan BMKG dan Stamet Biak. Arahkan mouse ke teks atau tekan tombol di kirinya untuk menjeda. Warna kuning berarti ada data yang gagal diambil atau tidak diperbarui.
- **Tombol lapisan (kanan atas):** pilihan peta dasar, awan Himawari dari NASA atau JMA, radar, dan garis batas distrik. Waktu citra dan skala warnanya tertulis di kiri bawah peta, atau di kiri atas pada HP tegak. Awan bukan curah hujan, dan bagian radar yang kosong belum tentu tidak hujan.
- **Memilih peta dasar:** untuk melihat awan dan radar, pakai "Polos", "Berwarna", atau "Jalan", karena lautnya satu warna. "Polos" paling sederhana, sedangkan "Berwarna" menampilkan hutan dan jalan. Keduanya mengikuti tema terang atau gelap. Jika gagal dimuat, peta kembali ke "Jalan".
- **Dua pilihan awan:** keduanya citra inframerah satelit Himawari, ada siang dan malam, dan tidak bisa menyala bersamaan. "Awan terbaru (Himawari, JMA)" lebih baru, biasanya terlambat 10–20 menit, tetapi rinciannya hanya sekitar 5 km. "Awan lebih rinci (Himawari, NASA)" rinciannya sekitar 2,4 km, tetapi biasanya terlambat 30 menit sampai 1 jam.

## Jika ada tanda masalah

- **"Status tidak bisa dipastikan":** data gagal diambil. Ini tidak berarti aman.
- **"Data tidak diperbarui":** data lebih tua dari 15 menit. Periksa keadaan layanan.
- **"Peringatan Papua dengan alamat yang tidak dikenali":** BMKG mungkin mengganti kode provinsi. Periksa situs BMKG, lalu sesuaikan `POLA_PAPUA` di `ambil_pd.py`.
- **"Nama yang tidak dikenali":** nama di teks Stamet Biak tidak cocok dengan distrik mana pun, jadi tidak ditandai di peta. Perbaiki teksnya atau tambahkan ejaannya di `EJAAN`.

## Penjelasan teknis

Bagian ini untuk yang merawat atau memperbaiki sistem. Tidak ada basis data dan tidak ada proses terpisah: satu program Python mengambil data, menyimpannya sebagai satu berkas JSON, dan menyajikan halaman peta. Semua penggambaran dilakukan browser.

### Skema infrastruktur

```
 SUMBER PERINGATAN          KOMPUTER INI (layanan systemd pdmapbik)
┌──────────────────┐       ┌──────────────────────────────────────────┐
│ BMKG             │ HTTPS │ jalankan.py                              │
│ daftar RSS + CAP ├──────>│  ├─ tiap 5 menit: ambil_pd.py            │
└──────────────────┘       │  │    unduh > saring > web/data.json     │
┌──────────────────┐  FTP  │  │                                       │
│ Stamet Biak      ├──────>│  └─ server web 127.0.0.1:8010            │
│ teks peringatan  │       │       menyajikan isi folder web/         │
└──────────────────┘       └────────────────────┬─────────────────────┘
                                                │ HTTP, hanya lokal
                                                v
 GAMBAR PETA               ┌──────────────────────────────────────────┐
┌──────────────────┐       │ BROWSER                                  │
│ OpenStreetMap    │       │  index.html + leaflet/   sekali          │
│ OpenFreeMap      │ HTTPS │  distrik.geojson         sekali          │
│ EOxCloudless     ├──────>│  data.json               tiap 1 menit    │
│ NASA GIBS        │       │                                          │
│ JMA              │       │                                          │
│ RainViewer       │       │  memilih, lalu menggambar peringatan     │
└──────────────────┘       └──────────────────────────────────────────┘
```

Gambar peta dasar, awan, dan radar diambil browser langsung dari penyedianya, tidak lewat `jalankan.py`. Jadi gangguan pada gambar peta tidak memengaruhi pengambilan peringatan, dan sebaliknya.

### Komponen

| Komponen | Tugas |
|---|---|
| `pdmapbik.service` | Menyalakan `jalankan.py` saat komputer hidup, dan menyalakannya lagi 30 detik setelah berhenti tidak sengaja |
| `jalankan.py` | Menjalankan server web di utas terpisah dan memanggil `ambil_pd.perbarui()` tiap 5 menit. Galat saat mengambil data hanya dicatat; jadwalnya tetap berjalan |
| `ambil_pd.py` | Mengunduh, memeriksa, dan menyaring kedua sumber, lalu menulis `web/data.json` |
| `web/index.html` | Seluruh tampilan: panel, peta, teks berjalan, dan lapisan. Tanpa proses build |

`data.json` ditulis ke berkas sementara lalu dipindahkan sekaligus, sehingga browser tidak pernah membaca berkas setengah jadi.

### Alur peringatan BMKG

1. Unduh daftar RSS. Hanya tautan dengan kode provinsi `CPU` (Papua) yang diikuti.
2. Jika ada peringatan untuk Papua, atau untuk distrik Biak–Supiori, yang kodenya lain, pengambilan dianggap gagal. Tujuannya supaya perubahan kode tidak terbaca sebagai "tidak ada peringatan".
3. Unduh tiap berkas CAP. Yang statusnya bukan `Actual` atau jenisnya `Cancel` diabaikan.
4. Poligon disimpan jika kotak luarnya menyentuh wilayah `KOTAK` di `ambil_pd.py`.
5. Distrik dianggap terdampak jika namanya disebut setelah "khususnya di", atau jika titiknya berada di dalam poligon.
6. Peringatan tanpa poligon dan distrik yang cocok dibuang. Jika ada poligon rusak sehingga kaitannya tidak pasti, hasilnya dianggap gagal, bukan aman.
7. Peringatan yang hilang dari daftar BMKG disimpan di `terakhir` sampai 24 jam setelah waktunya habis.

### Alur teks Stamet Biak

1. Unduh teks lewat FTP memakai isian `.env`.
2. Baca waktu mulai dan berakhir dari dua baris pertama. Jika bukan waktu, hasilnya dianggap gagal.
3. Cari nama distrik di dalam teks. Nama sebelum kata "meluas" masuk `berpotensi`, sesudahnya masuk `meluas`. Nama yang lebih panjang didahulukan, sehingga "Aimando Padaido" tidak terbaca sebagai "Padaido".
4. Nama di dalam daftar wilayah yang tidak cocok dengan distrik mana pun ditulis di `catatan`.
5. Berkas kosong saat peringatan masih berlaku ditahan satu kali (`kosong: true`). Kosong kedua kalinya berarti dicabut.

### Susunan `data.json`

```
dibuat            waktu berkas ini ditulis
distrik[]         nama, kabupaten, lintang, bujur
bmkg
  ok              false jika ada bagian yang gagal diambil
  dicek           pengambilan terakhir
  berhasil        pengambilan terakhir yang lengkap
  galat           penjelasan kegagalan, atau null
  peringatan[]    tautan, judul, kejadian, keparahan, mulai, berakhir,
                  uraian, distrik[], poligon[], poligon_cacat
  terakhir        peringatan yang sudah hilang dari daftar, atau null
stasiun
  status          ok, gagal, atau belum_diatur
  dicek, berhasil, galat
  kosong          true jika peringatan lama sedang ditahan
  isi             mulai, berakhir, teks, berpotensi[], meluas[], catatan[];
                  null jika tidak ada peringatan
```

Semua waktu disimpan dalam UTC dan baru diubah ke WIT di browser. Koordinat poligon berurutan `[lintang, bujur]`, sedangkan `distrik.geojson` mengikuti aturan GeoJSON, yaitu `[bujur, lintang]`.

### Jadwal pembaruan

| Data | Diperiksa tiap | Oleh | Jika gagal |
|---|---|---|---|
| BMKG dan Stamet Biak | 5 menit | `jalankan.py` | dicoba lagi pada jadwal berikutnya |
| `data.json` | 1 menit | browser | dicoba lagi 1 menit kemudian |
| Radar (jika dinyalakan) | 5 menit | browser | dicoba lagi sekitar 2 menit kemudian |
| Awan dari NASA (jika dinyalakan) | 10 menit | browser | dicoba lagi sekitar 2 menit kemudian |
| Awan dari JMA (jika dinyalakan) | 5 menit | browser | dicoba lagi sekitar 2 menit kemudian |

Dengan jadwal ini, peringatan baru tampil paling lama sekitar 6 menit setelah tersedia di sumbernya, ditambah waktu mengunduh.

### Cara halaman memilih yang ditampilkan

- **Berlaku atau tidak** dihitung browser dari waktu `berakhir`. Jadi peringatan tetap berakhir tepat waktu walau pengambilan data sedang gagal. Jam komputer yang membuka peta harus benar.
- **Kartu BMKG:** dipilih peringatan yang terakhir mulai. Jika tidak ada yang sedang berlaku, dipilih yang akan berlaku paling dekat. Yang lain yang belum mulai ditulis di baris "Berikutnya".
- **Kartu "Sudah berakhir":** hanya tampil jika tidak ada peringatan BMKG yang berlaku atau akan berlaku.
- **Wilayah Stamet Biak:** nama distrik di `data.json` dicocokkan dengan bentuknya di `distrik.geojson`.
- **Urutan lapisan, dari bawah:** peta dasar, awan (NASA atau JMA), radar, batas distrik, poligon BMKG, wilayah Stamet Biak, titik distrik.
- **Gambar ulang** hanya dilakukan jika isi peringatan berubah, supaya popup yang sedang dibaca tidak tertutup.
- **Pilihan pengguna** (tema, peta dasar, lapisan, dan legenda yang dilipat) disimpan di browser masing-masing, bukan di server.

### Saat terjadi gangguan

| Gangguan | Yang terjadi |
|---|---|
| BMKG tidak bisa diambil | Peringatan lama yang masih berlaku tetap tampil dengan tanda gagal. Jika tidak ada, tertulis "Status tidak bisa dipastikan" |
| FTP tidak bisa diambil | Teks terakhir tetap tampil dengan tanda gagal |
| Pengambilan data berhenti | Setelah 15 menit muncul "Data tidak diperbarui" |
| Layanan mati | Halaman yang sudah terbuka menampilkan "Data tidak diperbarui" dalam sekitar 1 menit. Halaman baru tidak bisa dibuka |
| Internet terputus | Panel, titik, dan batas distrik tetap tampil. Gambar peta, awan, dan radar kosong |
| JMA mengganti alamat citranya | Label awan menulis "citra gagal dimuat". Bagian peta lain tetap berjalan, dan awan dari NASA tetap bisa dipakai. Sesuaikan `JMA` di `web/index.html` |
| OpenFreeMap tidak bisa diakses, atau browser tidak mendukung WebGL | Peta kembali ke "Jalan" dengan pemberitahuan. Pilihan "Polos" atau "Berwarna" tetap tersimpan dan dicoba lagi saat halaman dibuka lagi |
| `distrik.geojson` gagal dimuat | Wilayah Stamet Biak tidak diarsir; titik distrik tetap ditandai. Dicoba lagi tiap menit |

### Keamanan

- Server hanya menerima sambungan dari komputer ini (`127.0.0.1`) dan hanya menyajikan isi folder `web/`. Berkas `.env` berada di luar folder itu. Server ini tidak punya login atau enkripsi, jadi jangan langsung dibuka ke jaringan atau internet.
- `.env` tidak ikut masuk git. Galat FTP hanya dicatat jenisnya, karena jawaban server bisa memuat nama akun.
- FTP mengirim akun dan kata sandi tanpa enkripsi. Pakai akun yang haknya terbatas, dan beralih ke FTPS atau SFTP jika servernya mendukung.
- Teks dari luar dimasukkan ke halaman sebagai teks biasa, bukan HTML.

## Berkas

| Berkas | Isi |
|---|---|
| `jalankan.py` | Pengambilan berkala dan server lokal |
| `ambil_pd.py` | Mengambil dan menyaring data |
| `data/distrik.csv` | Nama dan titik 24 distrik |
| `web/index.html` | Halaman peta |
| `web/ikon.svg` | Ikon tab browser |
| `web/distrik.geojson` | Batas 24 distrik |
| `web/leaflet/` | Pustaka peta Leaflet 1.9.4 |
| `web/maplibre/` | MapLibre GL JS 5.24.2 dan penghubungnya ke Leaflet 0.1.4, hanya dimuat jika peta "Polos" atau "Berwarna" dipilih |
| `web/data.json` | Data terakhir, dibuat otomatis |
| `.env.contoh` | Contoh isian FTP |
| `tes.py` | Uji pembacaan data, tanpa internet: `python3 tes.py` |

## Sumber data dan batasan

- Peringatan: BMKG, format CAP, hanya provinsi Papua (kode `CPU`), lalu disaring untuk Biak–Supiori.
- Titik distrik: [GeoNames](https://www.geonames.org/), lisensi CC BY 4.0. Titik mewakili distrik, bukan batas wilayahnya.
- Batas distrik: Badan Pusat Statistik (BPS), dibagikan OCHA lewat [HDX](https://data.humdata.org/dataset/cod-ab-idn), lisensi CC BY-IGO. Berlaku sejak April 2020, jadi pemekaran setelahnya belum tercakup. Diubah: diambil 24 distrik dan garisnya disederhanakan.
- Peta dasar: © kontributor OpenStreetMap, [OpenFreeMap](https://openfreemap.org/) © OpenMapTiles (gratis tanpa kunci, tanpa jaminan layanan; sebagian warnanya diubah), dan EOxCloudless 2020 (hanya untuk pemakaian nonkomersial).
- Awan lebih rinci: NASA GIBS, citra inframerah kanal 13 satelit Himawari. Radar: RainViewer, bukan radar resmi BMKG.
- Awan terbaru: diolah dari citra inframerah kanal 13 satelit Himawari, [Japan Meteorological Agency](https://www.jma.go.jp/bosai/map.html#contents=himawari), menurut [syarat pemakaian situs JMA](https://www.jma.go.jp/jma/en/copyright.html). Diubah: dipotong ke sekitar Biak–Supiori, dihaluskan, dan diwarnai ulang. Alamat citranya bukan API resmi, jadi bisa berubah sewaktu-waktu.
- Pustaka peta: [Leaflet](https://leafletjs.com/), lisensi di `web/leaflet/LICENSE`, dan [MapLibre](https://maplibre.org/), lisensi di `web/maplibre/`.
- Ini alat bantu pemantauan. Untuk keputusan keselamatan, rujuk kanal resmi BMKG.

## Memperbarui batas distrik

Hanya perlu jika ada pemekaran atau BPS memperbarui batasnya. Unduh arsip GeoJSON dari [HDX](https://data.humdata.org/dataset/cod-ab-idn), ambil `idn_admin3.geojson`, lalu jalankan dengan [mapshaper](https://github.com/mbloch/mapshaper):

```
npx mapshaper idn_admin3.geojson \
  -filter '["Biak Numfor","Supiori"].includes(adm2_name)' \
  -each 'nama=adm3_name, kabupaten=adm2_name' -filter-fields nama,kabupaten \
  -simplify visvalingam weighted interval=15 keep-shapes -clean \
  -o distrik.geojson precision=0.00001
```

Pindahkan hasilnya ke `web/`, lalu jalankan `python3 tes.py`. Nama distrik harus sama dengan `data/distrik.csv`.
