# Demo video script (target 2:45, hard limit 3:00)

Record at 1080p on https://deadringer.rus.my.id in a clean browser window (no bookmarks bar,
no other tabs). Narration is in English; the Indonesian notes (ID) explain what to do in each
scene. Do not show any SSH token or dashboard sign-in URL on screen.

| Time | Screen | Narration (English) |
|---|---|---|
| 0:00 to 0:15 | The first screen: headline on the left, the Witness bench on the right | "Banks still run COBOL. Old Python 2 code still calls modules Python 3 deleted. AI can translate both in seconds. But would you switch off the original on an AI's word?" |
| 0:15 to 0:30 | Point at the **COBOL** tab and the CardDemo description in the bench | "Dead Ringer doesn't ask you to trust the translation. It proves it. This is AWS CardDemo's interest batch job: unchanged COBOL, running under GnuCOBOL." |
| 0:30 to 0:55 | Choose **Naive port**, keep 150 cases, press **Run the Witness**; the stages and the progress bar move | "Here's a quick translation. The Witness feeds both programs the same generated bank data, a hundred and fifty cases, and compares every output field." |
| 0:55 to 1:15 | The red **Restless** verdict: the "Where they differ" table and the minimal input; then scroll to the field table with its red rows | "Restless. It shrank the failure to one account, one balance, one rate. The original never updates the last account, a real bug in the COBOL. A faithful port has to keep it, and now that's a visible decision, not a silent change." |
| 1:15 to 1:40 | Scroll back up, choose **Agent port**, press **Replay Agent Run**: Spec, Load original, Write port, Compare; green **Risen** verdict; every field row says Match | "Now the agents. The Archaeologist reads the COBOL and writes a Kiro spec. The Exorcist writes the port. The Witness tests it and sends any difference back. Risen in round one." |
| 1:40 to 1:55 | Open **Documents > Archaeologist spec**, scroll to the quirks; then click **Open the Certificate** | "The Archaeologist found the truncated interest and the last-account bug on its own. And here's the certificate: hashes of both programs, the seed, and the one command that reproduces it." |
| 1:55 to 2:15 | Click the **Python 2 / fpformat** tab, run **Naive port** (the `fix('', 0)` difference), then **Replay Agent Run** (Risen) | "Same engine, a different language: fpformat, a module Python 3 deleted. fix 2.675 to two places gives 2.68 here; modern Python gives 2.67. The naive port fails, the agents' port is equivalent." |
| 2:15 to 2:40 | Screen recording of the Kiro Crew Board (ringer-conductor, three workers, items accepted), then a quick look at `.kiro/` on GitHub (specs, steering, hooks, agents, skills) | "It also runs as a Kiro Crew app: a conductor dispatches the Archaeologist, Exorcist and Witness through the work ledger. Built with Kiro end to end: specs, steering that also steers the agents at runtime, hooks that re-run the Witness on every save, and Kiro CLI as the agents' model." |
| 2:40 to 2:50 | Back to the first screen | "Dead Ringer. Your legacy code is dead. Its replacement is a dead ringer. Here's the proof." |

## Recording checklist

- [ ] Run each scene once before recording so you know the timing (a 150-case run takes about
      30 seconds on the server; cut the wait in editing).
- [ ] Never speed the UI up so much that it looks fake.
- [ ] Use your own voice or a text-to-speech voice you have rights to; no copyrighted music.
- [ ] Upload to YouTube as **Public**, title: "Dead Ringer: proof, not translation (Kiroween 2026)".

## Catatan untuk kamu (ID)

- **Adegan 1 sampai 2:** buka situsnya. Layar pertama sudah memperlihatkan judul dan meja kerja
  Witness. Tunjuk tab *COBOL* dan deskripsi CardDemo.
- **Adegan 3 sampai 4:** pilih *Naive port*, lalu klik *Run the Witness*. Tunggu kotak merah
  *Restless*. Tunjukkan tabel "Where they differ" dan *Minimal input*, lalu scroll ke tabel field
  yang barisnya merah.
- **Adegan 5 sampai 6:** scroll kembali ke atas, pilih *Agent port*, lalu klik *Replay Agent Run*.
  Tunggu sampai kotak hijau *Risen*. Setelah itu buka *Documents > Archaeologist spec* dan klik
  *Open the Certificate*.
- **Adegan 7:** klik tab *Python 2 / fpformat*, jalankan *Naive port*, lalu *Replay Agent Run*.
- **Adegan 8:** pakai rekaman Board Kiro Crew. Kalau belum punya, minta Kiro menyambungkan lagi
  dashboard Crew di instabox, jalankan `ringer-conductor` dengan pesan
  `Resurrect corpses/carddemo`, dan rekam layarnya. Tunjukkan juga folder `.kiro/` di GitHub.
- Total harus **di bawah 3 menit**. Kalau kepanjangan, potong adegan 7 jadi 10 detik.
