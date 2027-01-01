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

- **Area berwarna:** poligon dari BMKG, diwarnai menurut tingkat keparahan.
- **Titik merah:** distrik yang disebut dalam peringatan yang masih berlaku.
- **Lingkaran putus-putus:** distrik yang dapat terdampak jika cuaca meluas.
- **Arsiran biru:** distrik yang menurut Stamet Biak berpotensi terdampak. Garis tepi biru putus-putus berarti cuaca dapat meluas ke distrik itu. Yang digambar adalah seluruh wilayah distrik, bukan batas hujan.
- **Kedua sumber bertumpuk:** arsiran biru tampil di atas warna BMKG. Klik wilayahnya untuk membaca keduanya. Tepinya bisa sedikit berbeda karena BMKG dan BPS memakai garis batas masing-masing.
- **Peringatan BMKG:** hanya satu kartu, yaitu yang terakhir berlaku. Peringatan yang belum mulai ditulis di baris "Berikutnya". Jika tidak ada yang berlaku, peringatan terakhir tampil sebagai "Sudah berakhir" selama 24 jam, hanya di panel. "Tidak lagi ada di daftar BMKG" berarti BMKG menghapusnya sebelum waktunya habis, jadi mungkin dicabut.
- **Teks berjalan:** merangkum peringatan BMKG dan Stamet Biak. Arahkan mouse ke teks atau tekan tombol di kirinya untuk menjeda. Warna kuning berarti ada data yang gagal diambil atau tidak diperbarui.
- **Tombol lapisan (kanan atas):** pilihan peta dasar, awan Himawari, radar, dan garis batas distrik. Jam datanya tertulis di kiri bawah peta. Awan bukan curah hujan, dan bagian radar yang kosong belum tentu tidak hujan.

## Jika ada tanda masalah

- **"Status tidak bisa dipastikan":** data gagal diambil. Ini tidak berarti aman.
- **"Data tidak diperbarui":** data lebih tua dari 15 menit. Periksa keadaan layanan.
- **"Peringatan Papua dengan alamat yang tidak dikenali":** BMKG mungkin mengganti kode provinsi. Periksa situs BMKG, lalu sesuaikan `POLA_PAPUA` di `ambil_pd.py`.
- **"Nama yang tidak dikenali":** nama di teks Stamet Biak tidak cocok dengan distrik mana pun, jadi tidak ditandai di peta. Perbaiki teksnya atau tambahkan ejaannya di `EJAAN`.

## Berkas

| Berkas | Isi |
|---|---|
| `jalankan.py` | Pengambilan berkala dan server lokal |
| `ambil_pd.py` | Mengambil dan menyaring data |
| `data/distrik.csv` | Nama dan titik 24 distrik |
| `web/index.html` | Halaman peta |
| `web/distrik.geojson` | Batas 24 distrik |
| `web/leaflet/` | Pustaka peta Leaflet 1.9.4 |
| `web/data.json` | Data terakhir, dibuat otomatis |
| `.env.contoh` | Contoh isian FTP |
| `tes.py` | Uji pembacaan data, tanpa internet: `python3 tes.py` |

## Sumber data dan batasan

- Peringatan: BMKG, format CAP, hanya provinsi Papua (kode `CPU`), lalu disaring untuk Biak–Supiori.
- Titik distrik: [GeoNames](https://www.geonames.org/), lisensi CC BY 4.0. Titik mewakili distrik, bukan batas wilayahnya.
- Batas distrik: Badan Pusat Statistik (BPS), dibagikan OCHA lewat [HDX](https://data.humdata.org/dataset/cod-ab-idn), lisensi CC BY-IGO. Berlaku sejak April 2020, jadi pemekaran setelahnya belum tercakup. Diubah: diambil 24 distrik dan garisnya disederhanakan.
- Peta dasar: © kontributor OpenStreetMap, OpenTopoMap (CC BY-SA), dan EOxCloudless 2020 (hanya untuk pemakaian nonkomersial).
- Awan: NASA GIBS, satelit Himawari. Radar: RainViewer, bukan radar resmi BMKG.
- Pustaka peta: [Leaflet](https://leafletjs.com/), lisensi di `web/leaflet/LICENSE`.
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
