"""Entry point aplikasi SPK Weighted Product + Machine Learning.

Jalankan:  python app.py   lalu buka  http://127.0.0.1:5000
"""
import os
import secrets

from flask import Flask, abort, g, render_template, request, session
from markupsafe import Markup
from werkzeug.security import generate_password_hash

from modules.auth_scale import auth_bp, login_required
from modules.criteria_alt import criteria_bp
from modules.db import BASE_DIR, SCHEMA, close_db, connect, get_db
from modules.ml_usermode import ml_bp
from modules.wp_report import hitung_wp, wp_bp

DEFAULT_USERS = [
    ("admin", "admin123", "Administrator", "admin"),
    ("penilai", "penilai123", "Tim Penilai", "penilai"),
    ("pimpinan", "pimpinan123", "Pimpinan Kedai Kusuma", "pimpinan"),
]

DEFAULT_SKALA = [
    (5, "Sangat baik"), (4, "Baik"), (3, "Cukup"), (2, "Kurang"), (1, "Sangat kurang"),
]

DEFAULT_KRITERIA = [
    ("C1", "Jumlah calon konsumen", "benefit", 30),
    ("C2", "Kemudahan akses", "benefit", 20),
    ("C3", "Biaya sewa", "cost", 15),
    ("C4", "Tingkat persaingan", "cost", 15),
    ("C5", "Fasilitas pendukung", "benefit", 10),
    ("C6", "Kenyamanan dan keamanan", "benefit", 10),
]

# DATA SIMULASI: nama jalan/kawasan berada di sekitar UIN Malang, tetapi titik lokasi
# dan skornya adalah ilustrasi, BUKAN hasil survei. Ganti dengan data lapangan.
# Format: (nama, keterangan, C1, C2, C3, C4, C5, C6). Untuk C3/C4 (cost): 5 = paling tinggi.
DEFAULT_ALTERNATIF = [
    ("Kedai Kusuma - Kantin Ma'had Putri", "Kompleks Ma'had Putri UIN Malang", 5, 4, 2, 2, 4, 5),
    ("Kantin Ma'had Putra", "Kompleks Ma'had Putra UIN Malang", 5, 4, 2, 3, 4, 5),
    ("Area Gerbang Utama UIN", "Jl. Gajayana, depan kampus 1", 5, 5, 5, 5, 4, 3),
    ("Area Gerbang Belakang UIN", "Sisi Jl. Sunan Kalijaga", 5, 4, 3, 4, 3, 3),
    ("Area Gedung Perkuliahan", "Lingkungan dalam kampus", 5, 3, 3, 2, 4, 5),
    ("Area Perpustakaan Pusat", "Lingkungan dalam kampus", 4, 3, 2, 1, 4, 5),
    ("Area Sport Center", "Lingkungan dalam kampus", 3, 3, 2, 2, 3, 4),
    ("Area Masjid Kampus", "Sekitar masjid UIN Malang", 4, 4, 2, 2, 4, 5),
    ("Ruko Gajayana Utara", "Jl. Gajayana arah Tlogomas", 4, 5, 4, 4, 4, 3),
    ("Ruko Gajayana Selatan", "Jl. Gajayana arah Dinoyo", 4, 5, 5, 4, 4, 3),
    ("Kios Gajayana Gang Kos Putri", "Gang permukiman kos, Jl. Gajayana", 4, 3, 2, 2, 3, 4),
    ("Lapak Trotoar Gajayana", "Tepi Jl. Gajayana", 4, 5, 2, 5, 1, 2),
    ("Kios Simpang Gajayana", "Jl. Simpang Gajayana", 3, 4, 3, 2, 3, 4),
    ("Ruko Pertigaan Gajayana", "Jl. Gajayana dekat pertigaan", 5, 5, 4, 3, 4, 4),
    ("Kios Sunan Kalijaga Depan", "Jl. Sunan Kalijaga", 5, 4, 3, 4, 3, 3),
    ("Kios Sunan Kalijaga Dalam", "Gang Jl. Sunan Kalijaga Dalam", 4, 3, 2, 3, 2, 3),
    ("Warung Sewa Sunan Ampel", "Jl. Sunan Ampel", 3, 4, 3, 3, 3, 4),
    ("Kios Sunan Ampel Timur", "Jl. Sunan Ampel sisi timur", 3, 3, 2, 2, 3, 3),
    ("Lapak Sunan Muria", "Jl. Sunan Muria", 2, 3, 2, 1, 2, 3),
    ("Kios Sunan Drajat", "Jl. Sunan Drajat", 2, 3, 2, 2, 2, 3),
    ("Ruko Joyosuko Utama", "Jl. Joyosuko", 4, 4, 3, 4, 3, 3),
    ("Kios Joyosuko Metro", "Jl. Joyosuko Metro", 4, 3, 3, 3, 3, 3),
    ("Lapak Joyosuko Gang", "Gang permukiman Joyosuko", 3, 2, 1, 2, 2, 3),
    ("Kios Joyosuko Selatan", "Jl. Joyosuko ujung selatan", 2, 2, 2, 2, 2, 2),
    ("Ruko Mertojoyo Utama", "Jl. Mertojoyo", 4, 4, 4, 4, 4, 4),
    ("Kios Mertojoyo Selatan", "Jl. Mertojoyo Selatan", 3, 3, 3, 4, 3, 3),
    ("Lapak Mertojoyo Blok Dalam", "Perumahan Mertojoyo", 2, 2, 2, 1, 2, 4),
    ("Food Court Mertojoyo", "Area kuliner Jl. Mertojoyo", 4, 4, 4, 5, 5, 4),
    ("Kios Joyo Utomo", "Jl. Joyo Utomo", 2, 3, 2, 2, 3, 4),
    ("Ruko Joyo Agung", "Jl. Joyo Agung", 2, 3, 3, 2, 3, 3),
    ("Lapak Joyo Grand", "Kawasan Joyo Grand", 2, 2, 3, 2, 3, 4),
    ("Ruko MT Haryono Dinoyo", "Jl. MT Haryono", 4, 5, 5, 5, 4, 3),
    ("Kios Pasar Dinoyo", "Sekitar Pasar Dinoyo", 3, 4, 3, 5, 3, 2),
    ("Lapak Malam Dinoyo", "Kawasan Dinoyo", 3, 4, 2, 4, 1, 2),
    ("Kios Dinoyo Gang Kos", "Gang permukiman Dinoyo", 3, 2, 2, 3, 2, 3),
    ("Ruko Raya Tlogomas", "Jl. Raya Tlogomas", 3, 5, 4, 4, 4, 3),
    ("Kios Tlogomas Dalam", "Gang di Tlogomas", 2, 2, 1, 2, 2, 3),
    ("Lapak Kanjuruhan", "Jl. Kanjuruhan", 2, 3, 2, 3, 1, 2),
    ("Kios Kanjuruhan Kampus", "Jl. Kanjuruhan dekat kampus sekitar", 3, 3, 2, 3, 3, 3),
    ("Ruko Sumbersari", "Jl. Sumbersari", 4, 5, 5, 5, 4, 3),
    ("Kios Sumbersari Gang", "Gang permukiman Sumbersari", 3, 2, 3, 4, 2, 2),
    ("Lapak Bendungan Sigura-gura", "Jl. Bendungan Sigura-gura", 3, 4, 3, 4, 2, 2),
    ("Kios Bendungan Sutami", "Jl. Bendungan Sutami", 2, 4, 4, 4, 3, 3),
    ("Ruko Veteran", "Jl. Veteran", 3, 5, 5, 4, 5, 4),
    ("Kios Watugong", "Jl. Watugong", 3, 3, 2, 3, 3, 3),
    ("Ruko Watugong Raya", "Jl. Watugong sisi jalan besar", 3, 4, 3, 3, 3, 3),
    ("Kios Kerto Raharjo", "Jl. Kerto Raharjo", 4, 3, 3, 4, 3, 3),
    ("Lapak Kerto Pamuji", "Jl. Kerto Pamuji", 3, 3, 3, 5, 2, 2),
    ("Kios Kertosariro", "Jl. Kertosariro", 3, 3, 3, 3, 2, 3),
    ("Kios Kertosentono", "Jl. Kertosentono", 3, 3, 3, 4, 3, 3),
    ("Ruko Ketawanggede", "Kawasan Ketawanggede", 4, 4, 4, 5, 3, 3),
    ("Kios Candi Gasek", "Jl. Candi VI, Gasek", 2, 2, 1, 1, 2, 5),
    ("Lapak Pesantren Gasek", "Sekitar pondok pesantren Gasek", 3, 2, 1, 1, 2, 4),
    ("Ruko Candi Panggung", "Jl. Candi Panggung", 2, 3, 4, 3, 3, 3),
    ("Kios Merjosari Raya", "Jl. Raya Merjosari", 3, 4, 3, 3, 3, 3),
    ("Lapak Lapangan Merjosari", "Sekitar Lapangan Merjosari", 3, 3, 1, 4, 2, 2),
    ("Kios Merjosari Dalam", "Gang permukiman Merjosari", 2, 2, 1, 2, 1, 2),
    ("Ruko Tata Surya", "Kawasan Jl. Tata Surya", 1, 3, 3, 2, 2, 3),
    ("Lapak Ujung Gang Buntu", "Gang buntu jauh dari kampus", 1, 1, 1, 1, 1, 2),
    ("Kios Tepi Sungai Metro", "Sekitar aliran Sungai Metro", 1, 2, 2, 1, 1, 1),
]


def init_db():
    """Buat tabel; isi data awal hanya pada database yang masih kosong."""
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            return
        with conn:  # satu transaksi
            for username, password, nama, role in DEFAULT_USERS:
                conn.execute(
                    "INSERT INTO users (username, password, nama_lengkap, role) VALUES (?, ?, ?, ?)",
                    (username, generate_password_hash(password), nama, role),
                )
            conn.executemany("INSERT INTO skala_penilaian (skor, keterangan) VALUES (?, ?)", DEFAULT_SKALA)
            conn.executemany(
                "INSERT INTO kriteria (kode_kriteria, nama_kriteria, jenis, bobot) VALUES (?, ?, ?, ?)",
                DEFAULT_KRITERIA,
            )
            skala_id = {r["skor"]: r["id"] for r in conn.execute("SELECT * FROM skala_penilaian")}
            kriteria_ids = [r["id"] for r in conn.execute("SELECT id FROM kriteria ORDER BY id")]
            penilai_id = conn.execute("SELECT id FROM users WHERE username = 'penilai'").fetchone()[0]
            for nomor, (nama, alamat, *skor) in enumerate(DEFAULT_ALTERNATIF, start=1):
                alt_id = conn.execute(
                    "INSERT INTO alternatif (kode_lokasi, nama_lokasi, alamat_keterangan) VALUES (?, ?, ?)",
                    (f"A{nomor:02d}", nama, alamat),
                ).lastrowid
                conn.executemany(
                    "INSERT INTO penilaian (alternatif_id, kriteria_id, skala_id, penilai_id) VALUES (?, ?, ?, ?)",
                    [(alt_id, k, skala_id[s], penilai_id) for k, s in zip(kriteria_ids, skor)],
                )
    finally:
        conn.close()


def load_secret_key():
    path = os.path.join(BASE_DIR, ".secret_key")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(secrets.token_hex(32))
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = load_secret_key()
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.teardown_appcontext(close_db)
    for bp in (auth_bp, criteria_bp, wp_bp, ml_bp):
        app.register_blueprint(bp)

    def csrf_field():
        token = session.setdefault("csrf", secrets.token_hex(16))
        return Markup('<input type="hidden" name="csrf" value="{}">').format(token)

    app.jinja_env.globals["csrf_field"] = csrf_field

    @app.before_request
    def cek_csrf():
        if request.method == "POST":
            token = session.get("csrf")
            if not token or request.form.get("csrf") != token:
                abort(400, "Sesi formulir kedaluwarsa. Muat ulang halaman.")

    @app.route("/")
    @login_required()
    def dashboard():
        db = get_db()
        jumlah = {
            "Alternatif": db.execute("SELECT COUNT(*) FROM alternatif").fetchone()[0],
            "Kriteria": db.execute("SELECT COUNT(*) FROM kriteria").fetchone()[0],
            "Skala": db.execute("SELECT COUNT(*) FROM skala_penilaian").fetchone()[0],
            "Prediksi tersimpan": db.execute("SELECT COUNT(*) FROM riwayat_prediksi").fetchone()[0],
        }
        hasil = hitung_wp(db)
        return render_template("dashboard.html", jumlah=jumlah, teratas=hasil["peringkat"][:5])

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", kode=403, pesan="Role Anda tidak punya akses ke halaman ini."), 403

    @app.errorhandler(400)
    def bad_request(e):
        g.setdefault("user", None)
        return render_template("error.html", kode=400, pesan=e.description), 400

    @app.errorhandler(404)
    def not_found(_e):
        g.setdefault("user", None)
        return render_template("error.html", kode=404, pesan="Halaman atau data tidak ditemukan."), 404

    return app


init_db()
app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
