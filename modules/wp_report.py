"""Modul 3 (NIM 240605110222): Mesin WP dinamis, peringkat, label 4 kelas, ekspor laporan."""
from datetime import datetime

import numpy as np
import pandas as pd
from flask import Blueprint, Response, render_template

from modules.auth_scale import login_required
from modules.db import get_db

wp_bp = Blueprint("wp", __name__)

# Urut dari terendah ke tertinggi
KELAS = ["Kurang Layak", "Cukup Layak", "Layak", "Sangat Layak"]
WARNA = {"Sangat Layak": "success", "Layak": "primary", "Cukup Layak": "warning", "Kurang Layak": "danger"}


@wp_bp.app_context_processor
def warna_kelas():
    return {"WARNA": WARNA}


def label_kelas(v, q1, q2, q3):
    if v >= q3:
        return "Sangat Layak"
    if v >= q2:
        return "Layak"
    if v >= q1:
        return "Cukup Layak"
    return "Kurang Layak"


def hitung_wp(db):
    """Hitung WP untuk SEMUA kriteria yang ada di database saat ini.

    Alternatif yang nilainya belum lengkap tidak diikutkan (dilaporkan terpisah).
    """
    kriteria = [dict(r) for r in db.execute("SELECT * FROM kriteria ORDER BY id")]
    total_bobot = sum(k["bobot"] for k in kriteria)
    for k in kriteria:
        k["w"] = k["bobot"] / total_bobot
        k["pangkat"] = k["w"] if k["jenis"] == "benefit" else -k["w"]

    nilai = {}
    for r in db.execute("SELECT p.alternatif_id, p.kriteria_id, s.skor FROM penilaian p "
                        "JOIN skala_penilaian s ON s.id = p.skala_id"):
        nilai.setdefault(r["alternatif_id"], {})[r["kriteria_id"]] = r["skor"]

    lengkap, belum_lengkap = [], []
    for a in db.execute("SELECT * FROM alternatif ORDER BY LENGTH(kode_lokasi), kode_lokasi"):
        skor = nilai.get(a["id"], {})
        if kriteria and all(k["id"] in skor for k in kriteria):
            item = dict(a)
            item["skor"] = [skor[k["id"]] for k in kriteria]
            item["S"] = float(np.prod([x ** k["pangkat"] for x, k in zip(item["skor"], kriteria)]))
            lengkap.append(item)
        else:
            belum_lengkap.append(dict(a))

    batas = None
    if lengkap:
        total_s = sum(i["S"] for i in lengkap)
        for i in lengkap:
            i["V"] = i["S"] / total_s
        # dibulatkan agar galat floating point tidak memisahkan nilai yang sebenarnya sama
        v_bulat = [round(i["V"], 12) for i in lengkap]
        batas = tuple(float(q) for q in np.percentile(v_bulat, [25, 50, 75]))
        for i, v in zip(lengkap, v_bulat):
            i["kelas"] = label_kelas(v, *batas)
        lengkap.sort(key=lambda i: -round(i["V"], 12))  # sort stabil: seri urut kode
        for peringkat, item in enumerate(lengkap, start=1):
            item["peringkat"] = peringkat

    return {"kriteria": kriteria, "peringkat": lengkap, "belum_lengkap": belum_lengkap,
            "batas": batas, "total_bobot": total_bobot}


@wp_bp.route("/wp")
@login_required()
def hasil():
    data = hitung_wp(get_db())
    distribusi = {k: sum(i["kelas"] == k for i in data["peringkat"]) for k in reversed(KELAS)}
    return render_template("wp/hasil.html", distribusi=distribusi, **data)


@wp_bp.route("/laporan")
@login_required("admin", "pimpinan")
def laporan():
    return render_template("wp/laporan.html", dicetak=datetime.now().strftime("%d-%m-%Y %H:%M"),
                           **hitung_wp(get_db()))


def aman_csv(teks):
    """Cegah teks dianggap rumus oleh Excel (CSV injection)."""
    return "'" + teks if teks.startswith(("=", "+", "-", "@", "\t", "\r")) else teks


@wp_bp.route("/laporan/csv")
@login_required("admin", "pimpinan")
def ekspor_csv():
    data = hitung_wp(get_db())
    kolom = ["Peringkat", "Kode", "Nama Lokasi", "Vektor S", "Vektor V", "Status Kelayakan"]
    df = pd.DataFrame(
        [[i["peringkat"], aman_csv(i["kode_lokasi"]), aman_csv(i["nama_lokasi"]), i["S"], i["V"], i["kelas"]]
         for i in data["peringkat"]], columns=kolom)
    # Pemisah ';' dan desimal ',' sesuai pengaturan Excel Indonesia; BOM agar UTF-8 terbaca
    isi = "﻿" + df.to_csv(index=False, sep=";", decimal=",", float_format="%.6f")
    nama_file = f"peringkat_wp_{datetime.now():%Y%m%d_%H%M}.csv"
    return Response(isi, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={nama_file}"})
