"""Ambil peringatan dini cuaca untuk Biak Numfor dan Supiori.

Sumber : CAP BMKG (provinsi Papua) dan teks peringatan Stamet Biak (FTP).
Hasil  : web/data.json
Dicoba dari terminal: python3 ambil_pd.py
"""

import csv
import ftplib
import io
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

FOLDER = Path(__file__).resolve().parent
BERKAS_DISTRIK = FOLDER / "data" / "distrik.csv"
BERKAS_ENV = FOLDER / ".env"
BERKAS_JSON = FOLDER / "web" / "data.json"

URL_DAFTAR = "https://www.bmkg.go.id/alerts/nowcast/id"
# Kode provinsi Papua. Alamat lain di daftar BMKG tidak diunduh.
POLA_PAPUA = re.compile(r"https://www\.bmkg\.go\.id/alerts/nowcast/id/CPU\d+_alert\.xml")
BATAS_WAKTU = 15  # detik per permintaan
SIMPAN_TERAKHIR = timedelta(hours=24)  # lama peringatan BMKG yang sudah berakhir tetap disimpan
# BMKG menolak identitas bawaan python-requests, jadi pakai nama program.
IDENTITAS = {"User-Agent": "pdmapbik/0.1 (python-requests)"}
CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"

# Kotak Biak-Supiori: lintang min, lintang maks, bujur min, bujur maks.
# Batas selatan berhenti sebelum Kepulauan Yapen.
KOTAK = (-1.42, -0.3, 134.5, 136.9)

# Ejaan lain di teks stasiun -> nama di distrik.csv
EJAAN = {"Poru": "Poiru", "Kep. Aruri": "Kepulauan Aruri", "Kep Aruri": "Kepulauan Aruri"}


def sekarang():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _utc(teks):
    waktu = datetime.fromisoformat(teks)
    if waktu.tzinfo is None:
        raise ValueError(f"waktu tanpa zona: {teks!r}")
    return waktu.astimezone(timezone.utc).isoformat()


def baca_distrik(berkas=BERKAS_DISTRIK):
    with open(berkas, encoding="utf-8") as f:
        baris = csv.DictReader(b for b in f if not b.startswith("#"))
        return [{"nama": b["nama"], "kabupaten": b["kabupaten"],
                 "lintang": float(b["lintang"]), "bujur": float(b["bujur"])} for b in baris]


# --- CAP BMKG ---------------------------------------------------------------

def _xml(isi):
    try:
        return ET.fromstring(isi.strip())
    except ET.ParseError as e:
        raise ValueError(f"XML rusak: {e}") from e


def _poligon(teks):
    """'-0.9,135.9 ...' -> [[lintang, bujur], ...]. Galat jika cacat."""
    titik = []
    for pasangan in (teks or "").split():
        lintang, bujur = map(float, pasangan.split(","))
        if not (-90 <= lintang <= 90 and -180 <= bujur <= 180):
            raise ValueError("koordinat di luar rentang")
        titik.append([lintang, bujur])
    if len(titik) < 4:
        raise ValueError("titik poligon kurang")
    return titik


def _di_kotak(poligon):
    lintang = [t[0] for t in poligon]
    bujur = [t[1] for t in poligon]
    return (min(lintang) <= KOTAK[1] and max(lintang) >= KOTAK[0]
            and min(bujur) <= KOTAK[3] and max(bujur) >= KOTAK[2])


def _di_dalam(lintang, bujur, poligon):
    dalam = False
    for (y1, x1), (y2, x2) in zip(poligon, poligon[1:] + poligon[:1]):
        if (y1 > lintang) != (y2 > lintang):
            if bujur < (x2 - x1) * (lintang - y1) / (y2 - y1) + x1:
                dalam = not dalam
    return dalam


def _disebut(uraian):
    """Nama distrik setelah 'khususnya di', dalam huruf kecil.
    BMKG kadang menulis nama distrik dengan huruf besar semua."""
    cocok = re.search(r"khususnya di (.*?)\.(?:\s|$)", uraian, re.S)
    return {n.strip().lower() for n in cocok[1].split(",")} if cocok else set()


def baca_daftar(isi, distrik):
    """RSS BMKG -> (tautan peringatan provinsi Papua, alamat asing), tanpa duplikat.

    Alamat asing: peringatan untuk Papua atau distrik Biak-Supiori yang alamatnya tidak
    cocok dengan POLA_PAPUA. Biasanya berarti BMKG mengganti kode provinsinya.
    """
    akar = _xml(isi)
    if akar.tag != "rss" or akar.find("channel") is None:
        raise ValueError("bukan RSS peringatan BMKG")
    nama = {d["nama"].lower() for d in distrik}
    tautan, asing = {}, {}
    for i in akar.iter("item"):
        alamat = (i.findtext("link") or "").strip()
        if POLA_PAPUA.fullmatch(alamat):
            tautan[alamat] = True
        elif (re.search(r"\bdi Papua$", (i.findtext("title") or "").strip(), re.I)
              or nama & _disebut(i.findtext("description") or "")):
            asing[alamat.rsplit("/", 1)[-1] or "tanpa alamat"] = True
    return list(tautan), list(asing)


def baca_cap(isi, distrik):
    """Satu CAP Papua -> peringatan untuk Biak-Supiori, atau None jika tidak terkait."""
    akar = _xml(isi)
    info = akar.find(CAP + "info")
    if akar.tag != CAP + "alert" or info is None:
        raise ValueError("bukan peringatan CAP 1.2")
    if akar.findtext(CAP + "status") != "Actual" or akar.findtext(CAP + "msgType") == "Cancel":
        return None

    def teks(nama):
        return (info.findtext(CAP + nama) or "").strip()

    poligon, cacat = [], 0
    for p in info.iter(CAP + "polygon"):
        try:
            titik = _poligon(p.text)
        except ValueError:
            cacat += 1
            continue
        if _di_kotak(titik):
            poligon.append(titik)

    uraian = teks("description")
    disebut = _disebut(uraian)
    kena = [d["nama"] for d in distrik
            if d["nama"].lower() in disebut
            or any(_di_dalam(d["lintang"], d["bujur"], p) for p in poligon)]
    if not poligon and not kena:
        if cacat:  # bisa jadi poligon Biak yang cacat; jangan dianggap aman
            raise ValueError(f"{cacat} poligon cacat, keterkaitan dengan Biak tidak bisa dipastikan")
        return None
    return {
        "judul": teks("headline") or teks("event"),
        "kejadian": teks("event"),
        "keparahan": teks("severity") or "Unknown",
        "mulai": _utc(teks("effective") or (akar.findtext(CAP + "sent") or "").strip()),
        "berakhir": _utc(teks("expires")),
        "uraian": uraian,
        "distrik": kena,
        "poligon": poligon,
        "poligon_cacat": cacat,
    }


def _unduh(sesi, url):
    jawaban = sesi.get(url, timeout=BATAS_WAKTU, headers=IDENTITAS)
    jawaban.raise_for_status()
    return jawaban.content


def _terakhir(lama, peringatan, kini):
    """Peringatan terakhir yang sudah tidak ada di daftar, karena BMKG menghapus yang lama. None jika tidak ada."""
    ada = {p["tautan"] for p in peringatan}
    batas = (datetime.fromisoformat(kini) - SIMPAN_TERAKHIR).isoformat()
    calon = [p for p in [*lama.get("peringatan", []), lama.get("terakhir")]
             if p and p["tautan"] not in ada and p["berakhir"] > batas]
    return max(calon, key=lambda p: (p["mulai"], p["tautan"]), default=None)


def ambil_bmkg(distrik, lama=None):
    """Jika ada yang gagal, peringatan lama yang masih berlaku tetap dipertahankan."""
    lama = lama or {}
    hasil = {"ok": False, "dicek": sekarang(), "berhasil": lama.get("berhasil"),
             "galat": None, "peringatan": []}
    galat, tautan = [], None
    gagal = (requests.RequestException, ValueError)
    with requests.Session() as sesi:
        try:
            tautan, asing = baca_daftar(_unduh(sesi, URL_DAFTAR), distrik)
            if asing:  # jangan sampai terbaca sebagai "tidak ada peringatan"
                galat.append("ada peringatan Papua dengan alamat yang tidak dikenali: " + ", ".join(asing))
        except gagal as e:
            galat.append(f"daftar peringatan: {e}")
        tidak_terbaca = set()
        for alamat in tautan or []:
            try:
                p = baca_cap(_unduh(sesi, alamat), distrik)
                if p:
                    hasil["peringatan"].append({"tautan": alamat, **p})
            except gagal as e:
                galat.append(f"{alamat.rsplit('/', 1)[1]}: {e}")
                tidak_terbaca.add(alamat)
    for p in lama.get("peringatan", []):
        if (tautan is None or p["tautan"] in tidak_terbaca) and p["berakhir"] > hasil["dicek"]:
            hasil["peringatan"].append(p)
    hasil["terakhir"] = _terakhir(lama, hasil["peringatan"], hasil["dicek"])
    if galat:
        hasil["galat"] = "; ".join(galat)
    else:
        hasil["ok"], hasil["berhasil"] = True, hasil["dicek"]
    return hasil


# --- Teks stasiun -----------------------------------------------------------

def _nama_dan_pola(distrik):
    """Nama terpanjang didahulukan, supaya 'Aimando Padaido' tidak ikut terbaca sebagai 'Padaido'."""
    nama = {d["nama"].lower(): d["nama"] for d in distrik}
    nama.update({k.lower(): v for k, v in EJAAN.items()})
    pola = "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in sorted(nama, key=len, reverse=True))
    return nama, re.compile(rf"(?<!\w)(?:{pola})(?!\w)", re.I)


def _cari_distrik(teks, distrik):
    nama, pola = _nama_dan_pola(distrik)
    return list(dict.fromkeys(nama[re.sub(r"\s+", " ", t).lower()] for t in pola.findall(teks)))


# Daftar distrik: dari kata "wilayah" sampai "sekitarnya", akhir kalimat, atau kalimat berikutnya.
POLA_WILAYAH = re.compile(
    r"\bwilayah\b(.*?)(?:\bsekitarnya\b|\.(?=\s|$)|\n\s*\n|\n\s*(?=Kondisi\b|Prakirawan\b|Dan\s+dapat\b)|$)",
    re.I | re.S)
# Kata yang wajar ada di dalam daftar dan bukan nama distrik.
KATA_BIASA = re.compile(
    r"\b(?:distrik|kecamatan|kec|wilayah|sebagian|bagian|sekitar|utara|selatan|timur|barat|tengah|di|ke)\b", re.I)


def _tidak_dikenal(teks, distrik):
    """Nama di daftar wilayah yang tidak cocok dengan distrik mana pun, misalnya karena salah eja."""
    teks = re.sub(r"\b(Kep|Kab|Kec)\.\s*", r"\1 ", teks, flags=re.I)  # titik singkatan bukan akhir kalimat
    teks = re.sub(r"\bKab(?:upaten)?\s+(?:Biak\s+Numfor|Supiori)\s*[:(]", ",", teks, flags=re.I)
    _, pola = _nama_dan_pola(distrik)
    hasil = {}
    for daftar in POLA_WILAYAH.findall(teks):
        for potongan in re.split(r"[,;:/()]|\bdan\b|\bserta\b", pola.sub(",", daftar), flags=re.I):
            if re.search(r"[^\W\d_]", KATA_BIASA.sub("", potongan)):
                hasil[" ".join(potongan.split())] = True
    return list(hasil)


def baca_teks_stasiun(teks, distrik):
    """Baris 1 dan 2: waktu mulai dan berakhir (UTC). Sisanya isi peringatan.

    Hasil None berarti berkasnya kosong: peringatan dicabut.
    """
    teks = teks.lstrip("\ufeff").strip()
    if not teks:
        return None
    baris = teks.splitlines()
    try:
        mulai, berakhir = (datetime.strptime(b.strip(), "%d-%m-%Y %H:%M").replace(tzinfo=timezone.utc)
                           for b in baris[:2])
    except ValueError as e:
        raise ValueError("dua baris pertama bukan waktu dd-mm-yyyy HH:MM") from e
    isi = "\n".join(baris[2:]).strip()
    awal, _, lanjut = isi.partition("meluas")
    berpotensi = _cari_distrik(awal, distrik)
    meluas = [n for n in _cari_distrik(lanjut, distrik) if n not in berpotensi]
    asing, catatan = _tidak_dikenal(isi, distrik), []
    if asing:
        catatan.append("Nama yang tidak dikenali, jadi tidak ditandai di peta: " + ", ".join(asing))
    if not berpotensi and not meluas:
        catatan.append("Tidak ada distrik yang ditandai di peta, karena tidak ada nama distrik yang terbaca")
    return {
        "mulai": mulai.isoformat(), "berakhir": berakhir.isoformat(), "teks": isi,
        "berpotensi": berpotensi,
        "meluas": meluas,
        "catatan": catatan,
    }


def baca_env(berkas=BERKAS_ENV):
    nilai = {}
    if berkas.exists():
        for baris in berkas.read_text(encoding="utf-8").splitlines():
            kunci, tanda, isi = baris.strip().partition("=")
            if tanda and not kunci.startswith("#"):
                nilai[kunci.strip()] = isi.strip().strip("\"'")
    return nilai


def _unduh_ftp(env):
    isi = io.BytesIO()
    with ftplib.FTP(env["PD_FTP_HOST"], timeout=BATAS_WAKTU) as ftp:
        ftp.login(env["PD_FTP_USER"], env["PD_FTP_PASS"])
        ftp.retrbinary(f"RETR {env['PD_FTP_PATH']}", isi.write)
    return isi.getvalue().decode("utf-8-sig", "replace")


def ambil_stasiun(distrik, lama=None, env=None):
    lama = lama or {}
    env = baca_env() if env is None else env
    hasil = {"status": "belum_diatur", "dicek": sekarang(), "berhasil": None,
             "galat": None, "isi": None,
             "kosong": False}  # True: berkas terbaca kosong, peringatan terakhir masih ditahan
    if not all(env.get(k) for k in ("PD_FTP_HOST", "PD_FTP_USER", "PD_FTP_PASS", "PD_FTP_PATH")):
        return hasil
    try:
        hasil["isi"] = baca_teks_stasiun(_unduh_ftp(env), distrik)
        isi_lama = lama.get("isi")
        if (hasil["isi"] is None and isi_lama and isi_lama["berakhir"] > hasil["dicek"]
                and not lama.get("kosong")):
            # Bisa jadi berkasnya sedang diunggah. Baru dianggap dicabut jika dua kali berturut-turut kosong.
            hasil["isi"], hasil["kosong"] = isi_lama, True
        hasil["status"], hasil["berhasil"] = "ok", hasil["dicek"]
    except (*ftplib.all_errors, ValueError) as e:
        # Jawaban server FTP bisa memuat nama akun, jadi hanya jenis galatnya yang dicatat.
        pesan = str(e) if isinstance(e, ValueError) else type(e).__name__
        hasil.update(status="gagal", galat=pesan,
                     berhasil=lama.get("berhasil"), isi=lama.get("isi"),
                     kosong=lama.get("kosong", False))
    return hasil


# --- Gabungan ---------------------------------------------------------------

def perbarui(berkas=BERKAS_JSON):
    """Satu kali pengambilan. Menulis data.json dan mengembalikan isinya."""
    try:
        lama = json.loads(berkas.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lama = {}
    distrik = baca_distrik()
    data = {
        "distrik": distrik,
        "bmkg": ambil_bmkg(distrik, lama.get("bmkg")),
        "stasiun": ambil_stasiun(distrik, lama.get("stasiun")),
        "dibuat": sekarang(),
    }
    sementara = berkas.with_suffix(".tmp")
    sementara.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(sementara, berkas)  # peta tidak pernah membaca berkas setengah jadi
    return data


def ringkas(data):
    b, s = data["bmkg"], data["stasiun"]
    bmkg = f"{len(b['peringatan'])} peringatan" + ("" if b["ok"] else f", GAGAL ({b['galat']})")
    stasiun = s["status"].replace("_", " ") + (f" ({s['galat']})" if s["galat"] else "")
    if s["kosong"]:
        stasiun += ", berkas kosong"
    if s["isi"] and s["isi"].get("catatan"):
        stasiun += f", CATATAN ({'; '.join(s['isi']['catatan'])})"
    return f"BMKG: {bmkg} | Stasiun: {stasiun}"


if __name__ == "__main__":
    print(ringkas(perbarui()))
