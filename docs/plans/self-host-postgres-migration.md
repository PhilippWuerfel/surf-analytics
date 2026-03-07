# Self-Host PostgreSQL Migration

Migrate from Supabase-hosted PostgreSQL to self-hosted PostgreSQL in Docker Compose on the VPS.

## Why

- Lower latency (Docker network vs internet round-trip to Supabase)
- No external dependency / connection limits
- No ongoing cost
- Simpler architecture (everything in one place)

## Prerequisites

- [ ] Add 2GB swap on VPS (safety net for OOM):
  ```bash
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
  ```
  Verify: `free -h`

No `pg_dump` / `psql` install needed on VPS — the backup script runs `pg_dump` inside the Docker container via `docker compose exec`.

## Migration Steps

### 1. Commit and deploy code changes

All code changes (env renames, merged backup script, docker-compose.prod.yml fixes) need to be on the VPS first.

```bash
# On laptop: commit and push
git add -A && git commit -m "..." && git push

# On VPS (as surf user):
cd /opt/git/surf-analytics
git pull
```

### 2. Rename env file on VPS

The code now expects `.envs/.app.prod` (was `.envs/.production`):

```bash
# On VPS (as surf user):
mv .envs/.production .envs/.app.prod
```

### 3. Create production postgres env file on VPS

```bash
cp .envs/.postgres.prod.example .envs/.postgres.prod
```

Edit `.envs/.postgres.prod` — set a strong password:
```
POSTGRES_DB=surfhub_db
POSTGRES_USER=surfhub
POSTGRES_PASSWORD=<strong-random-password>
```

Then update `.envs/.app.prod` with the same DB credentials:
```
POSTGRES_DB=surfhub_db
POSTGRES_USER=surfhub
POSTGRES_PASSWORD=<same-password>
POSTGRES_HOST=db-postgres
POSTGRES_PORT=5432
```

Set permissions:
```bash
chmod 640 .envs/.postgres.prod
chgrp github-actions .envs/.postgres.prod
```

### 4. Safety backup via Supabase dashboard

Take a backup through the Supabase dashboard (Settings > Database > Backups) as a safety net.

### 5. Transfer dump to VPS

The Supabase dump was already created locally. Transfer it:

```bash
# On laptop:
scp /home/heckmeck/Nextcloud/backups/local/db_2026-03-06_233536.sql.gz \
  surf@<vps>:/opt/git/surf-analytics/backups/
```

Create the backups directory first if needed:
```bash
# On VPS:
mkdir -p /opt/git/surf-analytics/backups
```

### 6. Start only the new Postgres container

```bash
docker compose -f docker-compose.prod.yml up -d db-postgres
```

Wait for it to be healthy:
```bash
docker compose -f docker-compose.prod.yml ps db-postgres
```

### 7. Restore the dump

```bash
./scripts/backup-database.sh --restore latest
```

Note: the `transaction_timeout` error is harmless (Postgres 18 client feature, our container runs Postgres 15).

### 8. Verify data

```bash
docker compose -f docker-compose.prod.yml exec db-postgres \
  psql -U surfhub -d surfhub_db -c "
    SELECT 'surf_surfspot' AS t, count(*) FROM surf_surfspot
    UNION ALL SELECT 'surf_surfsession', count(*) FROM surf_surfsession
    UNION ALL SELECT 'weather_weatherdata', count(*) FROM weather_weatherdata
    UNION ALL SELECT 'users_customuser', count(*) FROM users_customuser;
  "
```

Expected: ~96 spots, ~331 sessions, ~338k weather rows, 2 users.

### 9. Deploy the full stack

```bash
docker compose -f docker-compose.prod.yml down --timeout 30
docker compose -f docker-compose.prod.yml up -d --build
```

### 10. Run migrations

```bash
docker compose -f docker-compose.prod.yml exec surfhub uv run python manage.py migrate
```

### 11. Smoke test

- [ ] App loads at https://surfpulse.eu/
- [ ] Can log in
- [ ] Spots and sessions display correctly
- [ ] Forecast data present

### 12. Set up backups

Test:
```bash
./scripts/backup-database.sh
./scripts/backup-database.sh --list
```

Set up daily cron (see `scripts/BACKUP.md` for details):
```bash
crontab -e
```
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database.sh >> /var/log/db-backup.log 2>&1
```

**Off-host copies**: Backups on the same VPS aren't safe against disk failure. Set up periodic rsync or cloud sync (see `scripts/BACKUP.md`).

### 13. Decommission Supabase

Keep Supabase active for ~1 week as fallback. Once confident:
- [ ] Remove Supabase project (or pause it)
- [ ] Remove old connection strings from any env files

## Rollback

If something goes wrong, revert `.envs/.app.prod` to the Supabase connection string and redeploy:
```bash
docker compose -f docker-compose.prod.yml down --timeout 30
docker compose -f docker-compose.prod.yml up -d --build
```
