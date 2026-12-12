"""Modul 1 (NIM 240605110018): Multi-role Auth & CRUD Skala Penilaian."""
import functools
import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from modules.db import get_db

auth_bp = Blueprint("auth", __name__)
ROLES = ("admin", "penilai", "pimpinan")


@auth_bp.before_app_request
def muat_user():
    """Role selalu dibaca dari database, sehingga perubahan langsung berlaku."""
    uid = session.get("user_id")
    g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone() if uid else None


def login_required(*roles):
    """@login_required() = semua role; @login_required('admin') = admin saja."""
    def decorator(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("auth.login"))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        flash("Username atau password salah.", "danger")
    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


# ---------------- Kelola user (admin) ----------------
@auth_bp.route("/users")
@login_required("admin")
def users():
    db = get_db()
    edit_id = request.args.get("edit", type=int)
    edit = db.execute("SELECT * FROM users WHERE id = ?", (edit_id,)).fetchone() if edit_id else None
    rows = db.execute("SELECT * FROM users ORDER BY id").fetchall()
    return render_template("auth/users.html", rows=rows, edit=edit, roles=ROLES)


@auth_bp.route("/users/simpan", methods=["POST"])
@login_required("admin")
def users_simpan():
    db = get_db()
    uid = request.form.get("id", type=int)
    username = request.form.get("username", "").strip()
    nama = request.form.get("nama_lengkap", "").strip()
    role = request.form.get("role")
    password = request.form.get("password", "")
    if not username or not nama or role not in ROLES:
        flash("Username, nama lengkap, dan role wajib diisi.", "danger")
    elif not uid and len(password) < 6:
        flash("Password user baru minimal 6 karakter.", "danger")
    elif uid and password and len(password) < 6:
        flash("Password baru minimal 6 karakter.", "danger")
    elif uid == g.user["id"] and role != "admin":
        flash("Anda tidak bisa menurunkan role akun sendiri.", "danger")
    else:
        try:
            with db:
                if uid:
                    db.execute("UPDATE users SET username = ?, nama_lengkap = ?, role = ? WHERE id = ?",
                               (username, nama, role, uid))
                    if password:
                        db.execute("UPDATE users SET password = ? WHERE id = ?",
                                   (generate_password_hash(password), uid))
                else:
                    db.execute("INSERT INTO users (username, password, nama_lengkap, role) VALUES (?, ?, ?, ?)",
                               (username, generate_password_hash(password), nama, role))
            flash("User tersimpan.", "success")
        except sqlite3.IntegrityError:
            flash("Username sudah dipakai.", "danger")
    return redirect(url_for("auth.users"))


@auth_bp.route("/users/<int:uid>/hapus", methods=["POST"])
@login_required("admin")
def users_hapus(uid):
    if uid == g.user["id"]:
        flash("Akun yang sedang dipakai tidak bisa dihapus.", "danger")
    else:
        db = get_db()
        with db:
            db.execute("DELETE FROM users WHERE id = ?", (uid,))
        flash("User dihapus.", "success")
    return redirect(url_for("auth.users"))


# ---------------- CRUD skala penilaian (admin) ----------------
@auth_bp.route("/skala")
@login_required("admin")
def skala():
    db = get_db()
    edit_id = request.args.get("edit", type=int)
    edit = db.execute("SELECT * FROM skala_penilaian WHERE id = ?", (edit_id,)).fetchone() if edit_id else None
    rows = db.execute(
        "SELECT s.*, COUNT(p.id) AS dipakai FROM skala_penilaian s "
        "LEFT JOIN penilaian p ON p.skala_id = s.id GROUP BY s.id ORDER BY s.skor DESC"
    ).fetchall()
    return render_template("auth/skala.html", rows=rows, edit=edit)


@auth_bp.route("/skala/simpan", methods=["POST"])
@login_required("admin")
def skala_simpan():
    db = get_db()
    sid = request.form.get("id", type=int)
    skor = request.form.get("skor", type=int)
    keterangan = request.form.get("keterangan", "").strip()
    if skor is None or not 1 <= skor <= 100 or not keterangan:
        flash("Skor harus bilangan bulat 1-100 dan keterangan wajib diisi.", "danger")
    else:
        try:
            with db:
                if sid:
                    db.execute("UPDATE skala_penilaian SET skor = ?, keterangan = ? WHERE id = ?",
                               (skor, keterangan, sid))
                else:
                    db.execute("INSERT INTO skala_penilaian (skor, keterangan) VALUES (?, ?)", (skor, keterangan))
            flash("Skala tersimpan.", "success")
        except sqlite3.IntegrityError:
            flash("Skor tersebut sudah ada.", "danger")
    return redirect(url_for("auth.skala"))


@auth_bp.route("/skala/<int:sid>/hapus", methods=["POST"])
@login_required("admin")
def skala_hapus(sid):
    db = get_db()
    try:
        with db:
            db.execute("DELETE FROM skala_penilaian WHERE id = ?", (sid,))
        flash("Skala dihapus.", "success")
    except sqlite3.IntegrityError:
        flash("Skala masih dipakai pada data penilaian, tidak bisa dihapus.", "danger")
    return redirect(url_for("auth.skala"))
