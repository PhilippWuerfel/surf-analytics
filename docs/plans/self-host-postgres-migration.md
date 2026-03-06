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
- [ ] Install `pg_dump` / `psql` client tools on VPS (if not already):
  ```bash
  sudo apt install postgresql-client
  ```
- [ ] Verify client version: `pg_dump --version` (needs >= server version)

## Migration Steps

### 1. Create production postgres env file

```bash
cp .envs/.postgres.prod.example .envs/.postgres.prod
```

Edit `.envs/.postgres.prod` — set a strong password:
```
POSTGRES_DB=surfhub_db
POSTGRES_USER=surfhub
POSTGRES_PASSWORD=<strong-random-password>
```

### 2. Dump from Supabase (public schema only)

Dumps only the Django tables, skips Supabase internal schemas (`auth`, `storage`, `realtime`, `extensions`, etc.):

```bash
pg_dump --schema=public --no-owner --no-privileges --clean --if-exists \
  "postgresql://USER:PASS@SUPABASE_HOST:5432/DBNAME" \
  | gzip > backups/supabase-migration.sql.gz
```

### 3. Start only the new Postgres container

```bash
docker compose -f docker-compose.prod.yml up -d db-postgres
```

Wait for it to be healthy:
```bash
docker compose -f docker-compose.prod.yml ps db-postgres
```

### 4. Restore the dump into local Postgres

```bash
gunzip -c backups/supabase-migration.sql.gz \
  | docker compose -f docker-compose.prod.yml exec -T db-postgres \
    psql -U surfhub -d surfhub_db
```

### 5. Verify data

```bash
docker compose -f docker-compose.prod.yml exec db-postgres \
  psql -U surfhub -d surfhub_db -c "\dt"
```

Check row counts for key tables:
```bash
docker compose -f docker-compose.prod.yml exec db-postgres \
  psql -U surfhub -d surfhub_db -c "
    SELECT 'surf_surfspot' AS t, count(*) FROM surf_surfspot
    UNION ALL SELECT 'surf_surfsession', count(*) FROM surf_surfsession
    UNION ALL SELECT 'weather_weatherdata', count(*) FROM weather_weatherdata
    UNION ALL SELECT 'users_customuser', count(*) FROM users_customuser;
  "
```

### 6. Update production env

Edit `.envs/.production` — change DB connection to point at the local container:

```
POSTGRES_HOST=surfhub_db_prod
POSTGRES_PORT=5432
POSTGRES_DB=surfhub_db
POSTGRES_USER=surfhub
POSTGRES_PASSWORD=<same-password-as-step-1>
```

### 7. Deploy the full stack

```bash
docker compose -f docker-compose.prod.yml down --timeout 30
docker compose -f docker-compose.prod.yml up -d --build
```

### 8. Smoke test

- [ ] App loads at https://surfpulse.eu/
- [ ] Can log in
- [ ] Spots and sessions display correctly
- [ ] Forecast data present

### 9. Set up backups

Use `backup-database-docker.sh` which runs `pg_dump` inside the container via `docker compose exec`. No port exposure needed.

Test:
```bash
./scripts/backup-database-docker.sh
./scripts/backup-database-docker.sh --list
```

Set up daily cron (see `scripts/BACKUP-DOCKER.md` for details):
```bash
crontab -e
```
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database-docker.sh >> /var/log/db-backup.log 2>&1
```

### 10. Decommission Supabase

Keep Supabase active for ~1 week as fallback. Once confident:
- [ ] Remove Supabase project (or pause it)
- [ ] Remove old connection strings from any env files

## Rollback

If something goes wrong, revert `.envs/.production` to the Supabase connection string and redeploy:
```bash
docker compose -f docker-compose.prod.yml up -d --build
```
