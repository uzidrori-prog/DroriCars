# Deploying Drori Cars

Target: **car.vint-age.co.il** on the existing DigitalOcean droplet
`134.209.239.195`, alongside VINT-AGE (port 9898) and the gymbf static site.
Drori Cars runs on **port 8100** with its own service, nginx site and database.

| Thing | Where |
| --- | --- |
| Code | `/var/www/drori-cars` |
| Database | `/var/lib/drori-cars/app.db` (backups in `/var/lib/drori-cars/backups`) |
| Secrets | `/etc/drori-cars/app.env` (root, `chmod 600`) |
| Service | `drori-cars.service` → gunicorn on `127.0.0.1:8100` |
| nginx site | `/etc/nginx/sites-available/drori-cars.conf` |

---

## 0. DNS (do this first — nothing else works without it)

`vint-age.co.il` is served by **livedns.co.il** nameservers, so the record is
added in that control panel, not in DigitalOcean.

Add: **A record**, host `car`, value `134.209.239.195`, TTL 3600.

Check it has propagated:

```bash
dig +short car.vint-age.co.il
```

It must print `134.209.239.195` before you run certbot in step 4.

---

## 1. First-time server setup

Already done on 134.209.239.195 — these are the steps if the box is ever rebuilt.

```bash
ssh root@134.209.239.195
apt-get update && apt-get install -y python3-venv sqlite3
mkdir -p /var/www/drori-cars /var/lib/drori-cars /etc/drori-cars
git clone https://github.com/uzidrori-prog/DroriCars.git /var/www/drori-cars
```

The remote is **HTTPS, not SSH**: the droplet's GitHub key is a deploy key
scoped to the `vint-age` repo and cannot read this one. HTTPS works because
`DroriCars` is public. **If you make the repo private, `deploy.sh` will stop
being able to fetch** — fix it by generating a key on the droplet
(`ssh-keygen -t ed25519 -f /root/.ssh/dorori_cars_deploy`), adding the public
half as a deploy key on the repo, and switching the remote back to
`git@github.com:uzidrori-prog/DroriCars.git`.

## 2. Secrets (done — a random `FLASK_SECRET_KEY` was generated on the box)

```bash
cp /var/www/drori-cars/deploy/app.env.example /etc/drori-cars/app.env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # paste as FLASK_SECRET_KEY
nano /etc/drori-cars/app.env
chmod 600 /etc/drori-cars/app.env
```

## 3. Service

```bash
cp /var/www/drori-cars/deploy/drori-cars.service.example /etc/systemd/system/drori-cars.service
systemctl daemon-reload
systemctl enable drori-cars
chmod +x /var/www/drori-cars/deploy/deploy.sh
/var/www/drori-cars/deploy/deploy.sh          # installs deps, creates the DB, starts the service
```

## 4. nginx + HTTPS

```bash
cp /var/www/drori-cars/deploy/nginx.conf /etc/nginx/sites-available/drori-cars.conf
ln -s /etc/nginx/sites-available/drori-cars.conf /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx
certbot --nginx -d car.vint-age.co.il         # only after DNS resolves
```

certbot rewrites the site file with the 443 block and an 80→443 redirect, the
same way it did for `gymbf.vint-age.co.il`. Renewal is already on a timer for
the other certificates on this box.

## 5. Give the family their passwords

No account has a password until someone sets one, and **Uzi's account must be
first** because only the admin can hand out links. Bootstrap Uzi from the
server:

```bash
cd /var/www/drori-cars
set -a; . /etc/drori-cars/app.env; set +a
FLASK_APP=app.py .venv/bin/flask invite        # type: uzi
```

Open the printed link, choose a password, sign in — then use **Users → Create
password-setup link** in the app to generate a link for Keren, Lior and Alma and
send each of them theirs (WhatsApp is fine). Every link is single-use and
expires after 7 days; making a new one silently retires the old one.

## 6. Automatic deploys (optional)

`.github/workflows/deploy.yml` runs the tests and then executes `deploy.sh` over
SSH on every push to `main`. It needs three repository secrets:

| Secret | Value |
| --- | --- |
| `DEPLOY_HOST` | `134.209.239.195` |
| `DEPLOY_USER` | `root` |
| `DEPLOY_SSH_KEY` | a private key whose public half is in the droplet's `authorized_keys` |

Until those exist, deploy by hand: `ssh root@134.209.239.195 /var/www/drori-cars/deploy/deploy.sh`.

---

## Operating notes

**Logs**

```bash
journalctl -u drori-cars -f
tail -f /var/log/nginx/drori-cars.error.log
```

**Database.** SQLite in WAL mode, same as VINT-AGE — a plain `scp` of `app.db`
can miss recent writes. Use `sqlite3 app.db ".backup '/tmp/copy.db'"` (what
`deploy.sh` does) or copy `app.db`, `app.db-wal` and `app.db-shm` together.

**Schema changes.** The app calls `db.create_all()` at startup, which creates
missing *tables* but never alters existing ones. If a column is ever added to a
model, apply the matching `ALTER TABLE` by hand (or introduce Flask-Migrate at
that point).

**Locked out.** Five wrong passwords lock an account for 15 minutes. The admin
can clear it immediately with the **Unlock** button on the Users page.
