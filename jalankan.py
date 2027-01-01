"""Jalankan peta peringatan dini cuaca Biak-Supiori.

python3 jalankan.py   lalu buka http://localhost:8010   (berhenti: Ctrl+C)
"""

import signal
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import ambil_pd

ALAMAT = "127.0.0.1"  # hanya bisa dibuka dari komputer ini
PORT = 8010
JEDA = 5 * 60         # detik antarpengambilan


class Halaman(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *_):
        pass


def catat(pesan):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), pesan, flush=True)


def utama():
    try:
        server = ThreadingHTTPServer(
            (ALAMAT, PORT), partial(Halaman, directory=str(ambil_pd.BERKAS_JSON.parent)))
    except OSError as e:
        sys.exit(f"Port {PORT} tidak bisa dipakai ({e.strerror}). Mungkin peta ini sudah berjalan."
                 " Jika bukan, ganti PORT di jalankan.py.")
    berhenti = threading.Event()
    for sinyal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sinyal, lambda *_: berhenti.set())

    threading.Thread(target=server.serve_forever, daemon=True).start()
    catat(f"Peta: http://localhost:{PORT} (Ctrl+C untuk berhenti)")
    while not berhenti.is_set():
        try:
            catat(ambil_pd.ringkas(ambil_pd.perbarui()))
        except Exception as e:  # jadwal harus tetap berjalan
            catat(f"Pengambilan gagal, dicoba lagi nanti: {e!r}")
        berhenti.wait(JEDA)
    server.shutdown()
    server.server_close()
    catat("Berhenti")


if __name__ == "__main__":
    utama()
