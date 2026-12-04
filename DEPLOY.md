# Deploy: Dead Ringer website v2 (cinematic redesign)

The redesign is frontend-only plus one cosmetic backend template change
(`backend/deadringer/certificate.py` — CSS in the certificate HTML page; no API
or behaviour change). The backend serves the built frontend from
`RINGER_STATIC_DIR` (`/home/ubuntu/apps/dead-ringer/frontend/dist` per
`deploy/dead-ringer.service`), so deploying is: replace `frontend/dist`,
optionally update `certificate.py`, restart the service.

## Option A — fastest (prebuilt dist from the zip, no Node needed on the server)

```bash
# on your machine: copy the zip to the server
scp dead-ringer-website-v2.zip ubuntu@<host>:~/

# on the server
cd ~
unzip -o dead-ringer-website-v2.zip -d dead-ringer-v2
cd /home/ubuntu/apps/dead-ringer

# back up the current build, then swap in the new one
mv frontend/dist frontend/dist.bak
cp -r ~/dead-ringer-v2/frontend/dist frontend/dist

# optional: parchment certificate page (backend template, CSS only)
cp ~/dead-ringer-v2/backend/deadringer/certificate.py backend/deadringer/certificate.py

sudo systemctl restart dead-ringer
curl -s http://127.0.0.1:8070/api/corpses | head -c 120   # sanity check
```

Then hard-refresh https://deadringer.rus.my.id (Ctrl/Cmd+Shift+R). If anything
looks wrong, roll back with:

```bash
cd /home/ubuntu/apps/dead-ringer
rm -rf frontend/dist && mv frontend/dist.bak frontend/dist
sudo systemctl restart dead-ringer
```

## Option B — build from source (needs Node 20+ on the server or your machine)

```bash
cd frontend
npm ci
npm run build        # -> frontend/dist
npm test             # 6 frontend tests
```

Then deploy `frontend/dist` as in Option A.

## Notes

- No nginx change needed: nginx already proxies everything to the backend,
  which serves the static build.
- No new environment variables. The only new dependency is
  `@fontsource/cinzel` (self-hosted display font; already in
  `package.json`/`package-lock.json` and baked into the prebuilt dist).
- If you also want the new source in git: the working copy has a local commit
  with all changes; `git push` when ready. The Kiroween submission requires
  the repo to stay public with `/.kiro` visible — untouched by this change.
