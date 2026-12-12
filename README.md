# SPK Weighted Product + Machine Learning
Pemilihan Lokasi Usaha Kuliner di Sekitar Kampus - Kantin Ma'had Putri UIN Malang (Kedai Kusuma).

Flask, SQLite, Scikit-Learn, Pandas, Bootstrap 5 (disimpan lokal, jalan tanpa internet setelah instalasi).

## Instalasi & menjalankan
Butuh Python 3.10 atau lebih baru.

Windows (PowerShell / CMD):

    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    python app.py

Linux / macOS:

    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    python app.py

Jika PowerShell menolak `activate`, jalankan dari CMD.
Buka http://127.0.0.1:5000. `database.db` dibuat dan diisi otomatis saat pertama jalan.
Reset data: matikan aplikasi, hapus `database.db`, jalankan lagi.

## Akun default (ganti sebelum dipakai sungguhan)
| Username | Password | Role | Akses |
|---|---|---|---|
| admin | admin123 | admin | semua menu |
| penilai | penilai123 | penilai | input nilai, hasil WP, mode pengguna |
| pimpinan | pimpinan123 | pimpinan | hasil WP, laporan, ekspor, mode pengguna |

Mode Pengguna (`/mode-pengguna`) terbuka tanpa login. Riwayat prediksi hanya tampil untuk admin.

## Status data awal (penting)
60 alternatif adalah **data simulasi**: nama jalan/kawasan berada di sekitar UIN Malang,
tetapi titik lokasi dan skor 1-5 bersifat ilustrasi, bukan hasil survei.
Ganti dengan data lapangan/narasumber sebelum menarik kesimpulan.

## Metode
- Bobot: w_j = bobot_j / jumlah bobot
- Vektor S_i = hasil kali X_ij ^ (+w_j untuk benefit, -w_j untuk cost)
- Vektor V_i = S_i / jumlah S
- Label (kuartil V): >= Q3 Sangat Layak, >= Q2 Layak, >= Q1 Cukup Layak, sisanya Kurang Layak.
  Label bersifat **relatif**: kira-kira 25% lokasi selalu ada di tiap kelas (nilai kembar bisa menggeser jumlah).
- Untuk kriteria cost, skor menyatakan besarnya: 5 = paling mahal/paling ketat.

## Machine learning
- Fitur: skor semua kriteria aktif. Label: hasil WP.
- MLPClassifier (16, 8; ReLU; Adam, backpropagation; fitur distandarkan) vs DecisionTreeClassifier (entropy).
- Split 70:30 dan 80:20, stratified. random_state default 42 (bisa 18, 85, 222, 16).
- Model terbaik = F1-macro cross-validation tertinggi, lalu dilatih ulang dengan seluruh data.
- Metrik mengukur kemampuan meniru WP, bukan keberhasilan usaha nyata. Data hanya 60,
  sehingga angka mudah berubah saat random_state diganti.

## Skenario live demo
1. admin > Kriteria: ubah bobot, lalu lihat Hasil WP.
2. Tambah C7 dengan nilai awal "3 - Cukup", lalu ubah nilai beberapa lokasi di menu Penilaian.
   (Nilai seragam belum membedakan lokasi sebelum diubah.)
3. Buka Evaluasi ML (model dilatih ulang) dan Mode Pengguna (C7 otomatis muncul).
4. Jangan menghapus skala atau kriteria tanpa sengaja: penghapusan kriteria ikut menghapus nilainya.

## Struktur
    spk-kuliner-wp-ml/
    |-- app.py                  entry point + seeder
    |-- requirements.txt
    |-- README.md
    |-- .gitignore
    |-- modules/
    |   |-- __init__.py
    |   |-- db.py               koneksi + skema (bersama)
    |   |-- auth_scale.py       Modul 1 - 240605110018
    |   |-- criteria_alt.py     Modul 2 - 240605110085
    |   |-- wp_report.py        Modul 3 - 240605110222
    |   `-- ml_usermode.py      Modul 4 - 240605110016
    |-- templates/
    |   |-- base.html, dashboard.html, error.html
    |   |-- auth/               Modul 1
    |   |-- kriteria/           Modul 2
    |   |-- wp/                 Modul 3
    |   `-- ml/                 Modul 4
    `-- static/vendor/          Bootstrap 5.3.3

## Pembagian commit
Tiap anggota commit dari akun/laptopnya sendiri (cek `git config user.name` dan `user.email`).
Aplikasi baru bisa dijalankan setelah keempat modul masuk, karena `app.py` mengimpor semuanya.

    # Fondasi (disepakati satu orang)
    git init
    git add app.py modules/__init__.py modules/db.py requirements.txt README.md .gitignore static templates/base.html templates/error.html templates/dashboard.html
    git commit -m "Fondasi: skema database, seeder, layout"

    # 240605110018
    git add modules/auth_scale.py templates/auth
    git commit -m "Modul 1: auth multi-role dan CRUD skala"

    # 240605110085
    git add modules/criteria_alt.py templates/kriteria
    git commit -m "Modul 2: kriteria, alternatif, penilaian"

    # 240605110222
    git add modules/wp_report.py templates/wp
    git commit -m "Modul 3: mesin WP dan laporan"

    # 240605110016
    git add modules/ml_usermode.py templates/ml
    git commit -m "Modul 4: MLP, decision tree, mode pengguna"
