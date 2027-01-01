"""Uji pembacaan data. Tidak memakai internet, tidak membaca .env, dan tidak mengubah web/data.json.

python3 tes.py
"""

import ftplib
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import requests

sys.dont_write_bytecode = True
import ambil_pd as a  # noqa: E402

DISTRIK = a.baca_distrik()
ALAMAT = "https://www.bmkg.go.id/alerts/nowcast/id/"
ENV = {"PD_FTP_HOST": "h", "PD_FTP_USER": "akunrahasia", "PD_FTP_PASS": "sandirahasia", "PD_FTP_PATH": "p"}
KOTAK_BIAK_TIMUR = "-1.25,136.1 -1.25,136.3 -1.0,136.3 -1.0,136.1 -1.25,136.1"
KOTAK_RIAU = "1.0,101.0 1.0,102.0 2.0,102.0 2.0,101.0 1.0,101.0"


def cap(distrik="ABEPURA, BIAK TIMUR", poligon=KOTAK_BIAK_TIMUR, status="Actual", jenis="Alert",
        berakhir="2099-01-01T18:00:00+09:00"):
    return f"""<?xml version="1.0"?>
<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><status>{status}</status><msgType>{jenis}</msgType>
<sent>2027-01-01T15:45:00+09:00</sent><info><event>Hujan Lebat dan Petir</event><severity>Moderate</severity>
<effective>2027-01-01T16:00:00+09:00</effective><expires>{berakhir}</expires>
<headline>Hujan Lebat disertai Petir di Papua</headline>
<description>Hujan akan terjadi di sebagian wilayah Papua, khususnya di {distrik}. Tetap waspada.</description>
<area><polygon>{poligon}</polygon></area></info></alert>""".encode()


def rss(*butir):
    """butir: (judul, kode, distrik)"""
    return ("<rss><channel>" + "".join(
        f"<item><title>Hujan Lebat di {judul}</title><link>{ALAMAT}{kode}_alert.xml</link>"
        f"<description>Hujan di {judul}, khususnya di {distrik}. Waspada.</description></item>"
        for judul, kode, distrik in butir) + "</channel></rss>").encode()


def stasiun(isi, mulai=-10, berakhir=120):
    def waktu(menit):
        return (datetime.now(timezone.utc) + timedelta(minutes=menit)).strftime("%d-%m-%Y %H:%M")
    return f"{waktu(mulai)}\n{waktu(berakhir)}\n{isi}"


TEKS = """UPDATE Peringatan dini cuaca Kab.Biak Numfor tanggal 01 Januari 2027 pukul 13.03 WIT
Berpotensi terjadi hujan disertai angin kencang pada pukul 13.10 WIT di wilayah Kepulauan Aruri bagian selatan, Biak
Utara, Aimando Padaido, Biak Kota dan sekitarnya.

Dan dapat meluas ke wilayah Poru, Oridek, Biak Kota, dan sekitarnya
Kondisi ini diperkirakan masih akan berlangsung hingga pukul 14.30 WIT

Prakirawan BMKG Biak
https://www.bmkg.go.id"""


class Distrik(unittest.TestCase):
    def test_24_distrik_di_dalam_kotak(self):
        self.assertEqual(len(DISTRIK), 24)
        for d in DISTRIK:
            self.assertTrue(a.KOTAK[0] <= d["lintang"] <= a.KOTAK[1] and a.KOTAK[2] <= d["bujur"] <= a.KOTAK[3], d)

    def test_batas_memuat_setiap_distrik_dan_titiknya(self):
        isi = json.loads((a.BERKAS_JSON.parent / "distrik.geojson").read_text(encoding="utf-8"))
        batas = {f["properties"]["nama"]: f for f in isi["features"]}
        self.assertEqual(set(batas), {d["nama"] for d in DISTRIK})
        for d in DISTRIK:
            f = batas[d["nama"]]
            self.assertEqual(f["properties"]["kabupaten"], d["kabupaten"])
            bagian = f["geometry"]["coordinates"]
            if f["geometry"]["type"] == "Polygon":
                bagian = [bagian]
            tepi = [[[y, x] for x, y in b[0]] for b in bagian]
            self.assertTrue(any(a._di_dalam(d["lintang"], d["bujur"], t) for t in tepi), d["nama"])


class CapBmkg(unittest.TestCase):
    def test_nama_huruf_besar_dan_waktu(self):
        p = a.baca_cap(cap(poligon=KOTAK_RIAU), DISTRIK)
        self.assertEqual(p["distrik"], ["Biak Timur"])
        self.assertEqual(p["mulai"], "2027-01-01T07:00:00+00:00")

    def test_distrik_dari_poligon_saja(self):
        self.assertIn("Biak Timur", a.baca_cap(cap(distrik="ABEPURA"), DISTRIK)["distrik"])

    def test_yang_tidak_terkait_diabaikan(self):
        self.assertIsNone(a.baca_cap(cap("ABEPURA", KOTAK_RIAU), DISTRIK))
        self.assertIsNone(a.baca_cap(cap(jenis="Cancel"), DISTRIK))
        self.assertIsNone(a.baca_cap(cap(status="Test"), DISTRIK))

    def test_poligon_cacat_tidak_dianggap_aman(self):
        with self.assertRaises(ValueError):
            a.baca_cap(cap("ABEPURA", "rusak"), DISTRIK)


class AmbilBmkg(unittest.TestCase):
    PAPUA = ("Papua", "CPU1", "BIAK TIMUR")

    def ambil(self, daftar, detail=None, lama=None):
        def unduh(_sesi, url):
            isi = daftar if url == a.URL_DAFTAR else detail or cap()
            if isinstance(isi, Exception):
                raise isi
            self.diunduh.append(url)
            return isi
        self.diunduh = []
        with mock.patch.object(a, "_unduh", unduh):
            return a.ambil_bmkg(DISTRIK, lama)

    def test_hanya_papua_yang_diunduh(self):
        h = self.ambil(rss(self.PAPUA, ("Riau", "CRU1", "BANGKO"), ("Papua Barat", "CPB1", "KAIMANA"),
                           ("Papua Pegunungan", "CPP1", "ABENAHO")))
        self.assertTrue(h["ok"], h["galat"])
        self.assertEqual(len(h["peringatan"]), 1)
        self.assertEqual(self.diunduh, [a.URL_DAFTAR, f"{ALAMAT}CPU1_alert.xml"])

    def test_kode_papua_berubah_ditandai(self):
        h = self.ambil(rss(("Papua", "CPA1", "ABEPURA")))
        self.assertFalse(h["ok"])
        self.assertIn("CPA1_alert.xml", h["galat"])

    def test_distrik_biak_di_provinsi_lain_ditandai(self):
        self.assertFalse(self.ambil(rss(self.PAPUA, ("Papua Utara", "CPX1", "WARSA, SAMOFA")))["ok"])

    def test_gagal_mempertahankan_yang_masih_berlaku(self):
        lama = self.ambil(rss(self.PAPUA))
        for daftar, detail in ((requests.ConnectionError("putus"), None), (b"<html></html>", None),
                               (rss(self.PAPUA), b"<rusak")):
            h = self.ambil(daftar, detail, lama)
            self.assertFalse(h["ok"])
            self.assertEqual(len(h["peringatan"]), 1)
            self.assertEqual(h["berhasil"], lama["berhasil"])

    def test_gagal_membuang_yang_sudah_berakhir(self):
        lama = self.ambil(rss(self.PAPUA), cap(berakhir="2027-01-01T00:00:00+09:00"))
        lama["peringatan"][0]["berakhir"] = "2020-01-01T00:00:00+00:00"
        self.assertEqual(self.ambil(requests.ConnectionError("putus"), None, lama)["peringatan"], [])

    def test_hilang_dari_daftar(self):
        h = self.ambil(rss(), None, self.ambil(rss(self.PAPUA)))
        self.assertTrue(h["ok"])
        self.assertEqual(h["peringatan"], [])

    def test_terakhir_disimpan_setelah_dihapus_bmkg(self):
        lama = self.ambil(rss(self.PAPUA))
        self.assertIsNone(lama["terakhir"])
        h = self.ambil(rss(), None, lama)
        self.assertEqual(h["terakhir"], lama["peringatan"][0])
        self.assertEqual(self.ambil(rss(), None, h)["terakhir"], h["terakhir"])
        self.assertEqual(self.ambil(requests.ConnectionError("putus"), None, h)["terakhir"], h["terakhir"])
        self.assertIsNone(self.ambil(rss(self.PAPUA), None, h)["terakhir"])  # muncul lagi di daftar

    def test_terakhir_adalah_yang_paling_baru_mulai(self):
        dua = self.ambil(rss(self.PAPUA, ("Papua", "CPU2", "WARSA")))
        dua["peringatan"][0]["mulai"] = "2027-01-01T06:00:00+00:00"
        self.assertTrue(self.ambil(rss(), None, dua)["terakhir"]["tautan"].endswith("CPU2_alert.xml"))
        sisa = self.ambil(rss(("Papua", "CPU2", "WARSA")), None, dua)
        self.assertEqual(len(sisa["peringatan"]), 1)
        self.assertTrue(self.ambil(rss(), None, sisa)["terakhir"]["tautan"].endswith("CPU2_alert.xml"))

    def test_terakhir_dibuang_setelah_24_jam(self):
        lama = self.ambil(rss(self.PAPUA))
        for jam, ada in ((23, True), (25, False)):
            lama["peringatan"][0]["berakhir"] = (datetime.now(timezone.utc) - timedelta(hours=jam)).isoformat()
            self.assertEqual(bool(self.ambil(rss(), None, lama)["terakhir"]), ada)


class TeksStasiun(unittest.TestCase):
    def catatan(self, isi):
        return a.baca_teks_stasiun(stasiun(isi), DISTRIK)["catatan"]

    def test_teks_biasa(self):
        s = a.baca_teks_stasiun("\ufeff04-05-2026 00:34\r\n04-05-2026 03:00\r\n" + TEKS, DISTRIK)
        self.assertEqual((s["mulai"], s["berakhir"]), ("2026-05-04T00:34:00+00:00", "2026-05-04T03:00:00+00:00"))
        self.assertEqual(s["berpotensi"], ["Kepulauan Aruri", "Biak Utara", "Aimando Padaido", "Biak Kota"])
        self.assertEqual(s["meluas"], ["Poiru", "Oridek"])
        self.assertEqual(s["catatan"], [])

    def test_penulisan_lain_tanpa_tanda_palsu(self):
        for isi in ("Hujan di wilayah Kep. Aruri, Distrik Warsa dan Samofa.",
                    "Hujan di wilayah Kabupaten Biak Numfor: Warsa, Samofa. Waspada.",
                    "Hujan di wilayah Kab. Supiori (Supiori Barat, Supiori Timur) dan sekitarnya.",
                    "Hujan di wilayah Warsa\nDan dapat meluas ke wilayah Oridek\nKondisi ini berlangsung lama"):
            self.assertEqual(self.catatan(isi), [], isi)

    def test_salah_eja_ditandai(self):
        c = self.catatan(TEKS.replace("Oridek", "Oridekk").replace("Biak\nUtara", "Biak Utra"))
        self.assertEqual(len(c), 1)
        self.assertTrue(c[0].endswith(": Biak Utra, Oridekk"), c)

    def test_tanpa_distrik_ditandai(self):
        self.assertEqual(len(self.catatan("Hujan lebat diperkirakan terjadi.")), 1)
        self.assertEqual(len(self.catatan("")), 1)

    def test_kosong_dan_rusak(self):
        self.assertIsNone(a.baca_teks_stasiun("\ufeff \n", DISTRIK))
        with self.assertRaises(ValueError):
            a.baca_teks_stasiun("<html>\n403\n", DISTRIK)


class AmbilStasiun(unittest.TestCase):
    def ambil(self, isi, lama=None, env=ENV):
        with mock.patch.object(a, "_unduh_ftp", side_effect=[isi]):
            return a.ambil_stasiun(DISTRIK, lama, env)

    def test_belum_diatur(self):
        self.assertEqual(self.ambil("", env={})["status"], "belum_diatur")

    def test_gagal_menyimpan_isi_lama_tanpa_membocorkan_akun(self):
        lama = self.ambil(stasiun(TEKS))
        h = self.ambil(ftplib.error_perm("530 akunrahasia login incorrect"), lama)
        self.assertEqual((h["status"], h["isi"]), ("gagal", lama["isi"]))
        self.assertNotIn("rahasia", json.dumps(h))

    def test_kosong_sekali_ditahan_dua_kali_dicabut(self):
        lama = self.ambil(stasiun(TEKS))
        satu = self.ambil("", lama)
        self.assertEqual((satu["isi"], satu["kosong"]), (lama["isi"], True))
        dua = self.ambil("", satu)
        self.assertEqual((dua["isi"], dua["kosong"]), (None, False))

    def test_kosong_lalu_gagal_lalu_kosong(self):
        h = self.ambil("", self.ambil(stasiun(TEKS)))
        h = self.ambil(TimeoutError(), h)
        self.assertTrue(h["isi"] and h["kosong"])
        self.assertIsNone(self.ambil("", h)["isi"])

    def test_kosong_lalu_terisi_lagi(self):
        h = self.ambil(stasiun(TEKS), self.ambil("", self.ambil(stasiun(TEKS))))
        self.assertTrue(h["isi"])
        self.assertFalse(h["kosong"])

    def test_kosong_setelah_berakhir_langsung_dicabut(self):
        self.assertIsNone(self.ambil("", self.ambil(stasiun(TEKS, -120, -5)))["isi"])


class Gabungan(unittest.TestCase):
    def test_menulis_dan_meringkas(self):
        # Data lama dari versi sebelumnya belum punya 'kosong' dan 'catatan'.
        lama = {"stasiun": {"berhasil": None, "isi": None}}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(a, "_unduh", lambda _s, u: rss() if u == a.URL_DAFTAR else cap()), \
                mock.patch.object(a, "baca_env", lambda: ENV), \
                mock.patch.object(a, "_unduh_ftp", lambda _e: stasiun("Hujan di wilayah Warsaa.")):
            berkas = Path(folder) / "data.json"
            berkas.write_text(json.dumps(lama), encoding="utf-8")
            data = a.perbarui(berkas)
            self.assertEqual(json.loads(berkas.read_text(encoding="utf-8")), data)
            self.assertEqual([b.name for b in Path(folder).iterdir()], ["data.json"])
        self.assertIn("Warsaa", a.ringkas(data))


if __name__ == "__main__":
    unittest.main()
