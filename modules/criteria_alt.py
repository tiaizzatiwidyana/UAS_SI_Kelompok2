"""Modul 2 (NIM 240605110085): CRUD Kriteria, Bobot, Alternatif & Input Penilaian."""
import math
import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from modules.auth_scale import login_required
from modules.db import get_db

criteria_bp = Blueprint("criteria", __name__)


def daftar_skala(db):
    return db.execute("SELECT * FROM skala_penilaian ORDER BY skor DESC").fetchall()


# ---------------- Kriteria (admin) ----------------
@criteria_bp.route("/kriteria")
@login_required("admin")
def kriteria():
    db = get_db()
    edit_id = request.args.get("edit", type=int)
    edit = db.execute("SELECT * FROM kriteria WHERE id = ?", (edit_id,)).fetchone() if edit_id else None
    rows = db.execute("SELECT * FROM kriteria ORDER BY id").fetchall()
    total = sum(r["bobot"] for r in rows)
    nomor = len(rows) + 1
    kode_ada = {r["kode_kriteria"] for r in rows}
    while f"C{nomor}" in kode_ada:
        nomor += 1
    return render_template("kriteria/kriteria.html", rows=rows, edit=edit, total=total,
                           kode_baru=f"C{nomor}", skala=daftar_skala(db))


@criteria_bp.route("/kriteria/simpan", methods=["POST"])
@login_required("admin")
def kriteria_simpan():
    db = get_db()
    kid = request.form.get("id", type=int)
    kode = request.form.get("kode_kriteria", "").strip().upper()
    nama = request.form.get("nama_kriteria", "").strip()
    jenis = request.form.get("jenis")
    bobot = request.form.get("bobot", type=float)
    skor_awal = request.form.get("skala_awal", type=int)
    if not kode or not nama or jenis not in ("benefit", "cost") or bobot is None \
            or not math.isfinite(bobot) or bobot <= 0:
        flash("Lengkapi data. Bobot harus lebih besar dari 0.", "danger")
        return redirect(url_for("criteria.kriteria"))
    try:
        with db:
            if kid:
                db.execute("UPDATE kriteria SET kode_kriteria = ?, nama_kriteria = ?, jenis = ?, bobot = ? "
                           "WHERE id = ?", (kode, nama, jenis, bobot, kid))
            else:
                kid_baru = db.execute(
                    "INSERT INTO kriteria (kode_kriteria, nama_kriteria, jenis, bobot) VALUES (?, ?, ?, ?)",
                    (kode, nama, jenis, bobot)).lastrowid
                if skor_awal:  # isi nilai awal agar alternatif lama tetap bisa dihitung
                    db.execute("INSERT INTO penilaian (alternatif_id, kriteria_id, skala_id, penilai_id) "
                               "SELECT id, ?, ?, ? FROM alternatif", (kid_baru, skor_awal, g.user["id"]))
        flash("Kriteria tersimpan. Perhitungan WP otomatis mengikuti.", "success")
    except sqlite3.IntegrityError:
        flash("Kode kriteria sudah dipakai atau skala awal tidak valid.", "danger")
    return redirect(url_for("criteria.kriteria"))


@criteria_bp.route("/kriteria/<int:kid>/hapus", methods=["POST"])
@login_required("admin")
def kriteria_hapus(kid):
    db = get_db()
    with db:
        db.execute("DELETE FROM kriteria WHERE id = ?", (kid,))
    flash("Kriteria beserta nilainya dihapus.", "success")
    return redirect(url_for("criteria.kriteria"))


# ---------------- Alternatif (admin) ----------------
@criteria_bp.route("/alternatif")
@login_required("admin")
def alternatif():
    db = get_db()
    edit_id = request.args.get("edit", type=int)
    edit = db.execute("SELECT * FROM alternatif WHERE id = ?", (edit_id,)).fetchone() if edit_id else None
    rows = db.execute("SELECT * FROM alternatif ORDER BY LENGTH(kode_lokasi), kode_lokasi").fetchall()
    nomor = len(rows) + 1
    kode_ada = {r["kode_lokasi"] for r in rows}
    while f"A{nomor:02d}" in kode_ada:
        nomor += 1
    return render_template("kriteria/alternatif.html", rows=rows, edit=edit, kode_baru=f"A{nomor:02d}")


@criteria_bp.route("/alternatif/simpan", methods=["POST"])
@login_required("admin")
def alternatif_simpan():
    db = get_db()
    aid = request.form.get("id", type=int)
    kode = request.form.get("kode_lokasi", "").strip().upper()
    nama = request.form.get("nama_lokasi", "").strip()
    alamat = request.form.get("alamat_keterangan", "").strip()
    if not kode or not nama:
        flash("Kode dan nama lokasi wajib diisi.", "danger")
        return redirect(url_for("criteria.alternatif"))
    try:
        with db:
            if aid:
                db.execute("UPDATE alternatif SET kode_lokasi = ?, nama_lokasi = ?, alamat_keterangan = ? "
                           "WHERE id = ?", (kode, nama, alamat, aid))
            else:
                aid = db.execute("INSERT INTO alternatif (kode_lokasi, nama_lokasi, alamat_keterangan) "
                                 "VALUES (?, ?, ?)", (kode, nama, alamat)).lastrowid
                flash("Alternatif ditambahkan. Silakan isi nilainya.", "success")
                return redirect(url_for("criteria.nilai_form", aid=aid))
        flash("Alternatif tersimpan.", "success")
    except sqlite3.IntegrityError:
        flash("Kode lokasi sudah dipakai.", "danger")
    return redirect(url_for("criteria.alternatif"))


@criteria_bp.route("/alternatif/<int:aid>/hapus", methods=["POST"])
@login_required("admin")
def alternatif_hapus(aid):
    db = get_db()
    with db:
        db.execute("DELETE FROM alternatif WHERE id = ?", (aid,))
    flash("Alternatif dihapus.", "success")
    return redirect(url_for("criteria.alternatif"))


# ---------------- Input penilaian (admin & penilai) ----------------
@criteria_bp.route("/penilaian")
@login_required("admin", "penilai")
def penilaian():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM kriteria").fetchone()[0]
    rows = db.execute(
        "SELECT a.*, COUNT(p.id) AS terisi FROM alternatif a "
        "LEFT JOIN penilaian p ON p.alternatif_id = a.id "
        "GROUP BY a.id ORDER BY LENGTH(a.kode_lokasi), a.kode_lokasi"
    ).fetchall()
    return render_template("kriteria/penilaian.html", rows=rows, total=total)


@criteria_bp.route("/penilaian/<int:aid>", methods=["GET", "POST"])
@login_required("admin", "penilai")
def nilai_form(aid):
    db = get_db()
    alt = db.execute("SELECT * FROM alternatif WHERE id = ?", (aid,)).fetchone()
    if alt is None:
        abort(404)
    kriteria_rows = db.execute("SELECT * FROM kriteria ORDER BY id").fetchall()
    skala = daftar_skala(db)
    if request.method == "POST":
        valid = {s["id"] for s in skala}
        pilihan = {k["id"]: request.form.get(f"k{k['id']}", type=int) for k in kriteria_rows}
        if any(v not in valid for v in pilihan.values()):
            flash("Semua kriteria wajib dinilai.", "danger")
        else:
            with db:
                db.executemany(
                    "INSERT INTO penilaian (alternatif_id, kriteria_id, skala_id, penilai_id) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT (alternatif_id, kriteria_id) "
                    "DO UPDATE SET skala_id = excluded.skala_id, penilai_id = excluded.penilai_id",
                    [(aid, kid, sid, g.user["id"]) for kid, sid in pilihan.items()])
            flash(f"Nilai {alt['kode_lokasi']} tersimpan.", "success")
            return redirect(url_for("criteria.penilaian"))
    nilai = {r["kriteria_id"]: r["skala_id"] for r in
             db.execute("SELECT kriteria_id, skala_id FROM penilaian WHERE alternatif_id = ?", (aid,))}
    return render_template("kriteria/nilai_form.html", alt=alt, kriteria=kriteria_rows, skala=skala, nilai=nilai)
