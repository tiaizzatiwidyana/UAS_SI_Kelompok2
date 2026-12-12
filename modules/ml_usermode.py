"""Modul 4 (NIM 240605110016): MLP (Backpropagation) vs Decision Tree + Mode Pengguna."""
import json
import warnings
from collections import Counter
from datetime import datetime

from flask import Blueprint, flash, g, render_template, request
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from modules.auth_scale import login_required
from modules.db import get_db
from modules.wp_report import KELAS, hitung_wp

ml_bp = Blueprint("ml", __name__)

SEED_DEFAULT = 42
MIN_DATA = 20
SPLITS = [("70:30", 0.30), ("80:20", 0.20)]
LABEL = list(reversed(KELAS))  # urutan tampil: Sangat Layak -> Kurang Layak
_cache = {}


def buat_model(seed):
    return {
        "MLP (Backpropagation)": make_pipeline(
            StandardScaler(),
            MLPClassifier(hidden_layer_sizes=(16, 8), activation="relu", solver="adam",
                          learning_rate_init=0.01, max_iter=2000, random_state=seed)),
        "Decision Tree": DecisionTreeClassifier(criterion="entropy", random_state=seed),
    }


def ambil_dataset(db):
    data = hitung_wp(db)
    X = [i["skor"] for i in data["peringkat"]]
    y = [i["kelas"] for i in data["peringkat"]]
    return data, X, y


def cek_dataset(y):
    """Kembalikan pesan jika data tidak cukup untuk dilatih, atau None."""
    jumlah = Counter(y)
    if len(y) < MIN_DATA:
        return f"Butuh minimal {MIN_DATA} alternatif bernilai lengkap (saat ini {len(y)})."
    if len(jumlah) < 2 or min(jumlah.values()) < 2:
        return "Butuh minimal 2 kelas, masing-masing minimal 2 data. Variasikan nilai alternatif."
    return None


def evaluasi(X, y, seed):
    hasil = []
    for nama_split, porsi_uji in SPLITS:
        X_latih, X_uji, y_latih, y_uji = train_test_split(
            X, y, test_size=porsi_uji, random_state=seed, stratify=y)
        model_hasil = []
        for nama, model in buat_model(seed).items():
            pred = model.fit(X_latih, y_latih).predict(X_uji)
            p, r, f1, support = precision_recall_fscore_support(y_uji, pred, labels=LABEL, zero_division=0)
            model_hasil.append({
                "nama": nama,
                "akurasi": accuracy_score(y_uji, pred),
                "per_kelas": list(zip(LABEL, p, r, f1, support)),
                "rata": (p.mean(), r.mean(), f1.mean()),
                "cm": confusion_matrix(y_uji, pred, labels=LABEL).tolist(),
            })
        hasil.append({"split": nama_split, "n_latih": len(y_latih), "n_uji": len(y_uji), "model": model_hasil})
    return hasil


def validasi_silang(X, y, seed):
    """F1-macro cross-validation, dipakai memilih model terbaik (tidak bergantung satu split)."""
    lipat = min(5, min(Counter(y).values()))
    cv = StratifiedKFold(n_splits=lipat, shuffle=True, random_state=seed)
    skor = {nama: float(cross_val_score(model, X, y, cv=cv, scoring="f1_macro").mean())
            for nama, model in buat_model(seed).items()}
    return lipat, skor


def model_terbaik(X, y, seed):
    """Pilih model terbaik lalu latih ulang dengan seluruh data. Di-cache per isi data."""
    kunci = (seed, tuple(map(tuple, X)), tuple(y))
    if kunci not in _cache:
        _, skor = validasi_silang(X, y, seed)
        nama = max(skor, key=skor.get)
        model = buat_model(seed)[nama].fit(X, y)
        _cache.clear()
        _cache[kunci] = (nama, model, skor[nama])
    return _cache[kunci]


@ml_bp.route("/ml")
@login_required("admin")
def evaluasi_page():
    seed = request.args.get("random_state", str(SEED_DEFAULT)).strip()
    if not (seed.isascii() and seed.isdigit() and int(seed) < 2 ** 32):
        flash("random_state harus bilangan bulat 0 sampai 4294967295. Dipakai nilai 42.", "warning")
        seed = SEED_DEFAULT
    seed = int(seed)
    _, X, y = ambil_dataset(get_db())
    pesan = cek_dataset(y)
    konteks = {"seed": seed, "pesan": pesan, "label": LABEL, "n": len(y),
               "distribusi": {k: y.count(k) for k in LABEL}}
    if not pesan:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            konteks["hasil"] = evaluasi(X, y, seed)
            konteks["lipat"], konteks["cv"] = validasi_silang(X, y, seed)
        konteks["terbaik"] = max(konteks["cv"], key=konteks["cv"].get)
    return render_template("ml/evaluasi.html", **konteks)


@ml_bp.route("/mode-pengguna", methods=["GET", "POST"])
def mode_pengguna():
    """Terbuka untuk umum (tanpa login): pengguna hanya memilih skor, tanpa bobot."""
    db = get_db()
    data, X, y = ambil_dataset(db)
    skala = db.execute("SELECT * FROM skala_penilaian ORDER BY skor DESC").fetchall()
    skor_valid = {s["skor"] for s in skala}
    pesan = cek_dataset(y)
    prediksi = None

    if request.method == "POST" and not pesan:
        nama = request.form.get("nama_lokasi_uji", "").strip()[:100]
        skor = [request.form.get(f"k{k['id']}", type=int) for k in data["kriteria"]]
        if not nama or any(s not in skor_valid for s in skor):
            flash("Isi nama lokasi dan semua skor kriteria.", "danger")
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)
                nama_model, model, f1_cv = model_terbaik(X, y, SEED_DEFAULT)
            kelas = str(model.predict([skor])[0])
            keyakinan = float(max(model.predict_proba([skor])[0]))
            rincian = {k["kode_kriteria"]: s for k, s in zip(data["kriteria"], skor)}
            with db:
                db.execute("INSERT INTO riwayat_prediksi (nama_lokasi_uji, input_json, hasil_prediksi, waktu) "
                           "VALUES (?, ?, ?, ?)",
                           (nama, json.dumps(rincian), kelas, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            prediksi = {"nama": nama, "kelas": kelas, "model": nama_model, "f1": f1_cv, "keyakinan": keyakinan}

    riwayat = []
    if g.user and g.user["role"] == "admin":
        riwayat = db.execute("SELECT * FROM riwayat_prediksi ORDER BY id DESC LIMIT 20").fetchall()
    return render_template("ml/mode_pengguna.html", kriteria=data["kriteria"], skala=skala,
                           pesan=pesan, prediksi=prediksi, riwayat=riwayat)
