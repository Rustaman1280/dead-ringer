# Panduan submission (Bahasa Indonesia)

File ini untuk kamu, bukan untuk juri. Semua yang dikirim ke juri berbahasa Inggris dan ada di
folder ini:

| File | Isinya | Dipakai di |
|---|---|---|
| `devpost.md` | Deskripsi project dan write-up "How Kiro was used" | Form Devpost |
| `video-script.md` | Naskah video adegan per adegan, plus catatan bahasa Indonesia | Rekaman video |
| `blog-post.md` | Draft blog | dev.to, Medium, atau Hashnode |
| `social-post.md` | Post sosial yang diawali `#KiroweenHackathon26` | X, LinkedIn, atau Bluesky |

**Deadline: Jumat 4 Desember 2026 pukul 14:00 PT = Sabtu 5 Desember pukul 05:00 WIB.**
Kirim paling lambat Jumat sore WIB supaya ada cadangan waktu.

## Ringkasan isi write-up (terjemahan bebas)

- **Masalah:** AI sekarang bisa menerjemahkan kode lama dengan cepat, tapi tidak ada yang berani
  mematikan sistem lama hanya karena "kata AI sudah benar". Bagian yang sulit adalah membuktikan
  kode baru berperilaku sama persis.
- **Solusi:** Dead Ringer menjalankan program asli (tanpa diubah) dan port baru dengan ribuan
  input acak yang sama, lalu membandingkan setiap field output. Hasilnya *Risen* (terbukti sama,
  ada sertifikat yang bisa diulang dengan satu perintah) atau *Restless* (ditunjukkan input
  terkecil yang membuat keduanya berbeda).
- **Dua corpse:** CardDemo dari AWS (COBOL) dan `fpformat` (modul Python 2 yang dihapus di
  Python 3). Jebakan keduanya sama: pembulatan. CardDemo memotong bunga, tidak membulatkan.
  fpformat membulatkan teks desimal, jadi `fix(2.675, 2)` = `2.68`, sedangkan Python modern
  memberi `2.67`.
- **Agen:** Archaeologist menulis spec dari kode lama, Exorcist menulis port, dan Witness menguji.
  Kedua corpse bangkit di round 1, dan agen menemukan quirk-nya sendiri, termasuk bug asli di
  CardDemo: akun terakhir tidak pernah di-update.
- **Pemakaian Kiro:** Kiro IDE (Autopilot, mengerjakan banyak task semalaman), Kiro CLI (jadi
  "otak" agen), Kiro Crew (conductor dan 3 worker lewat work ledger), specs, steering (aturan yang
  sama dipakai Kiro saat coding dan dipakai agen saat runtime), hooks (Witness otomatis jalan saat
  file port disimpan, DEVLOG otomatis), MCP (server ledger Crew), dan PBT (Hypothesis). **Kiro
  Powers tidak dipakai**, dan itu ditulis jujur.

## Checklist yang harus kamu kerjakan

### Hari ini atau besok
- [ ] **Instabox:** pastikan sandbox tidak auto-stop atau auto-suspend. URL demo hanya hidup
      selama sandbox menyala, dan juri menilai setelah 4 Desember.
- [ ] Buka https://8000-agrcyge6hba4ohrdhajqtlqq4q.instabox.tech dan coba kedua corpse.
- [ ] **Rekaman Kiro Crew:** jalankan lagi `ringer-conductor` di instabox (localhost:5477)
      sambil merekam layar Board. Bahan ini untuk adegan 8 di video.
- [ ] Baca `devpost.md`. Kalau ada yang tidak kamu pahami atau tidak setuju, tanyakan ke Kiro.

### Video (2 sampai 3 Desember)
- [ ] Rekam mengikuti `video-script.md`. Total harus **di bawah 3 menit**.
- [ ] Jangan sampai token SSH instabox atau link sign-in dashboard terlihat di layar.
- [ ] Tanpa musik berhak cipta.
- [ ] Upload ke YouTube dengan status **Public**.

### Blog dan sosial
- [ ] Publikasikan `blog-post.md` di dev.to, Medium, atau Hashnode. Kalimat "written as part of
      the Kiroween 2026 hackathon" harus tetap ada.
- [ ] Posting `social-post.md`. Hashtag `#KiroweenHackathon26` harus ada **di awal** post.
- [ ] Simpan kedua URL-nya untuk form Devpost.

### Form Devpost
- [ ] Category: **Resurrection**
- [ ] Bonus: **Best Student Project**. Siapkan LinkedIn, email kampus, tahun dan jurusan, serta
      nama kampus.
- [ ] Bonus: **Best Kiro Crew App**. Pakai URL repo yang sama.
- [ ] Bonus: Blog dan Social (isi URL-nya).
- [ ] URL repo: https://github.com/Rustaman1280/dead-ringer. Pastikan lisensi MIT tampil di
      bagian About.
- [ ] URL app: link instabox di atas.
- [ ] URL video YouTube.
- [ ] Isi deskripsi dan write-up dari `devpost.md`.
- [ ] **Klik Submit**, jangan cuma disimpan sebagai draft.

### Setelah lomba
- [ ] Buat token SSH instabox yang baru di dashboard instabox.
- [ ] Kembalikan setelan memori Crew di laptop:
      `kirocrew config set agent.resource_critical_gb 2.0`
- [ ] Kalau perlu, hapus agen Crew dari level user: `python3 scripts/install-crew-agents.py --remove`
