"""Fondasi bersama: koneksi SQLite dan skema 6 tabel (3NF)."""
import os
import sqlite3

from flask import g

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password      TEXT NOT NULL,
    nama_lengkap  TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'penilai', 'pimpinan'))
);
CREATE TABLE IF NOT EXISTS skala_penilaian (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    skor        INTEGER NOT NULL UNIQUE CHECK (skor > 0),
    keterangan  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kriteria (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    kode_kriteria  TEXT NOT NULL UNIQUE,
    nama_kriteria  TEXT NOT NULL,
    jenis          TEXT NOT NULL CHECK (jenis IN ('benefit', 'cost')),
    bobot          REAL NOT NULL CHECK (bobot > 0)
);
CREATE TABLE IF NOT EXISTS alternatif (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    kode_lokasi        TEXT NOT NULL UNIQUE,
    nama_lokasi        TEXT NOT NULL,
    alamat_keterangan  TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS penilaian (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    alternatif_id  INTEGER NOT NULL REFERENCES alternatif(id) ON DELETE CASCADE,
    kriteria_id    INTEGER NOT NULL REFERENCES kriteria(id) ON DELETE CASCADE,
    skala_id       INTEGER NOT NULL REFERENCES skala_penilaian(id) ON DELETE RESTRICT,
    penilai_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    UNIQUE (alternatif_id, kriteria_id)
);
CREATE TABLE IF NOT EXISTS riwayat_prediksi (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_lokasi_uji  TEXT NOT NULL,
    input_json       TEXT NOT NULL,
    hasil_prediksi   TEXT NOT NULL,
    waktu            TEXT NOT NULL
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """Satu koneksi per request."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()
