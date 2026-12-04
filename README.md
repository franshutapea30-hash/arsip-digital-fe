# Frontend Arsip Digital Instansi

Portal web Django (server-side rendering) untuk **Arsip Digital Instansi**.
Repo ini hanya berisi antarmuka; seluruh data diambil dari backend DRF
(`arsip-digital-be`) lewat HTTP.

## Fitur antarmuka

1. Login/registrasi dengan sesi JWT di sisi server
2. Dashboard statistik + tren 6 bulan + arsip perlu perhatian
3. Daftar arsip: pencarian, filter kategori/status/klasifikasi, paginasi
4. Detail arsip, unggah berkas, unduh, verifikasi checksum
5. Form tambah/ubah/hapus arsip (khusus arsiparis/admin)
6. Kategori bertingkat
7. Peminjaman: ajukan, setujui, tolak, kembalikan, perbarui status terlambat
8. Jadwal retensi + daftar arsip siap dimusnahkan
9. Jejak audit (admin) dan laporan + ekspor CSV
10. Notifikasi dalam aplikasi dan halaman profil

## Tampilan

- **Mode gelap/terang**: tombol di topbar, preferensi tersimpan di `localStorage`,
  default mengikuti `prefers-color-scheme`.
- **Responsif**: sidebar menjadi drawer di layar < 860px, tabel bisa digeser,
  grid menyesuaikan hingga 1 kolom di ponsel.

## Menjalankan

Backend harus hidup lebih dulu di `http://127.0.0.1:8003`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export DB_NAME=arsip_fe DB_USER=postgres DB_PASSWORD=postgres DB_HOST=127.0.0.1 DB_PORT=5432
export API_BASE_URL=http://127.0.0.1:8003/api

python manage.py migrate
python manage.py runserver 0.0.0.0:8004
```

Akun demo (dari seeder backend):

| Username | Password | Peran |
|---|---|---|
| `admin` | `Admin12345!` | Administrator |
| `arsiparis` | `Arsip12345!` | Arsiparis |
| `staf` | `Staf12345!` | Staf |

## Tes

```bash
python manage.py test
```

Tes memalsukan (`mock`) seluruh panggilan ke backend, jadi backend tidak perlu
hidup saat menjalankan unit test.

## Variabel lingkungan

| Variabel | Default | Keterangan |
|---|---|---|
| `API_BASE_URL` | `http://127.0.0.1:8003/api` | Alamat API backend |
| `API_TIMEOUT` | `20` | Timeout request (detik) |
| `DB_NAME` | `arsip_fe` | Database sesi Django |
| `DB_USER` / `DB_PASSWORD` | `postgres` | Kredensial DB |
| `DB_HOST` / `DB_PORT` | `127.0.0.1:5432` | Lokasi DB |
| `DJANGO_SECRET_KEY` | dev key | Ganti di produksi |
| `DJANGO_DEBUG` | `1` | `0` untuk produksi |