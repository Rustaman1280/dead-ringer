# Demo video script (target 2:45, hard limit 3:00)

Record at 1080p. Use the public URL in a clean browser window (no bookmarks bar, no other tabs).
Narration is in English; the Indonesian notes (ID) explain what to do in each scene.
Do not show the instabox SSH token or any dashboard sign-in URL on screen.

| Time | Screen | Narration (English) |
|---|---|---|
| 0:00 to 0:15 | Title: the Dead Ringer masthead on the public site | "Banks still run COBOL. Old Python 2 code still calls modules Python 3 deleted. AI can translate both in seconds. But would you switch off the original on an AI's word?" |
| 0:15 to 0:30 | Scroll to the CardDemo corpse card | "Dead Ringer doesn't ask you to trust the translation. It proves it. This is AWS CardDemo's interest batch job, byte-for-byte unchanged COBOL, running under GnuCOBOL." |
| 0:30 to 0:55 | Select **Naive port**, press **Summon the Witness**, the ritual steps move, a tombstone cracks | "Here's a quick translation. The Witness feeds both programs the same generated bank data, hundreds of cases, and compares every output field." |
| 0:55 to 1:15 | The Restless panel: the field, original vs port, and the minimal input | "Restless. It found the smallest input where they disagree. The original never updates the last account, a real bug in the COBOL. A faithful port has to keep it, and now that's a visible decision, not a silent change." |
| 1:15 to 1:40 | Press **Replay the agent resurrection**: Excavate, Exhume, Exorcise, Witness, Risen; tombstones rise | "Now the agents. The Archaeologist reads the COBOL and writes a Kiro spec. The Exorcist writes the port. The Witness tests it, and sends any counterexample back. Risen in round one." |
| 1:40 to 1:55 | Open **The Archaeologist's spec**, scroll to quirks; then open the certificate | "The Archaeologist found the truncated interest and the last-account bug on its own. And here's the certificate: hashes of both programs, the seed, and the one command that reproduces it." |
| 1:55 to 2:15 | Click the **Python 2** tab (fpformat), run Naive, show `fix('', 0)` mismatch; then Replay agents, Risen | "Same engine, different grave: fpformat, deleted from Python 3. fix 2.675 to two places gives 2.68 here; modern Python gives 2.67. The naive port fails, the agents' port rises." |
| 2:15 to 2:40 | Screen recording of the Kiro Crew Board (ringer-conductor, three workers, items accepted), then a quick look at `.kiro/` in the repo (specs, steering, hooks, agents) | "It also runs as a Kiro Crew app: a conductor dispatches the Archaeologist, Exorcist and Witness through the work ledger. Built with Kiro end to end: specs, steering that also steers the agents at runtime, hooks that re-run the Witness on every save, and Kiro CLI as the agents' model." |
| 2:40 to 2:50 | Back to the masthead | "Dead Ringer. Your legacy code is dead. Its replacement is a dead ringer. Here's the proof." |

## Recording checklist

- [ ] Run each witness once before recording so you know the timing (about 15 s on the VM).
- [ ] Set **Generated cases** to 150 for CardDemo so the witness finishes fast on camera.
- [ ] Cut waiting time in editing; never speed up the UI so much it looks fake.
- [ ] Use your own voice or a text-to-speech voice you have rights to; no copyrighted music.
- [ ] Upload to YouTube as **Public**, title: "Dead Ringer: proof, not translation (Kiroween 2026)".

## Catatan untuk kamu (ID)

- **Adegan 1 sampai 2:** buka URL publik dan tampilkan judul serta kartu CardDemo. Intinya: AI
  bisa menerjemahkan kode lama, tapi siapa yang berani percaya?
- **Adegan 3 sampai 4:** pilih *Naive port* lalu klik *Summon the Witness*. Tunggu nisan retak,
  lalu tunjukkan tabel "Original vs Port". Jelaskan bahwa ini input terkecil yang membuat
  keduanya berbeda.
- **Adegan 5 sampai 6:** klik *Replay the agent resurrection*. Tunjukkan langkah-langkahnya
  bergerak sampai *Risen*, lalu buka spec dan sertifikatnya.
- **Adegan 7:** klik tab *Python 2* dan ulangi dengan port naive, lalu replay agen.
- **Adegan 8:** pakai rekaman Board Kiro Crew. Kalau belum punya, jalankan lagi di instabox
  (localhost:5477) sambil merekam layar. Tunjukkan juga folder `.kiro/` di GitHub.
- Total harus **di bawah 3 menit**. Kalau kepanjangan, potong adegan 7 jadi 10 detik saja.
