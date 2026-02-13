# ATM9 Server Stats (Open Source)

A lightweight toolkit for Minecraft ATM9 servers:
- auto-backup script (`scripts/autosave.sh`)
- data generator (`scripts/generate_web_data.py`)
- static dashboard frontend (`web/index.html`)

This repo is prepared for public GitHub sharing.

## Project Structure

```text
atm9-server-stats-open/
  scripts/
    autosave.sh
    generate_web_data.py
  web/
    index.html
    mcdata/.gitkeep
  examples/
    players.sample.json
    sessions.sample.json
  .gitignore
  LICENSE
  README.md
```

## 1) Requirements

- Linux server
- Python 3.9+
- `tmux`
- Minecraft server logs and `world/stats`
- Nginx (or any static file server)

## 2) Generate JSON data

Run manually:

```bash
python3 scripts/generate_web_data.py \
  --server-dir /opt/atm9 \
  --out-dir /var/www/html/mcdata \
  --session-limit 5000
```

Output files:
- `/var/www/html/mcdata/players.json`
- `/var/www/html/mcdata/sessions.json`

## 3) Serve dashboard

Copy `web/index.html` to your web root (for example `/var/www/html/index.html`).

The page expects JSON under `/mcdata/players.json` and `/mcdata/sessions.json`.

## 4) Enable auto-backup

Example:

```bash
export TMUX_SESSION=atm9
export SERVER_DIR=/opt/atm9
export BACKUP_DIR=/opt/atm9/backups
export RETENTION_DAYS=2

bash scripts/autosave.sh
```

## 5) Cron examples

Generate web data every 5 minutes:

```cron
*/5 * * * * /usr/bin/python3 /path/to/scripts/generate_web_data.py --server-dir /opt/atm9 --out-dir /var/www/html/mcdata --session-limit 5000 >> /var/log/atm9-generate.log 2>&1
```

Backup every 30 minutes:

```cron
*/30 * * * * TMUX_SESSION=atm9 SERVER_DIR=/opt/atm9 BACKUP_DIR=/opt/atm9/backups RETENTION_DAYS=2 /bin/bash /path/to/scripts/autosave.sh >> /var/log/atm9-backup.log 2>&1
```

## 6) Publish to GitHub

```bash
cd atm9-server-stats-open
git init
git add .
git commit -m "Initial open-source release"
git branch -M main
git remote add origin <your-github-repo-url>
git push -u origin main
```

## Notes

- Do not commit real server saves, backups, logs, or secrets.
- `examples/*.sample.json` is safe demo data for visitors.
