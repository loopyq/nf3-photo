# Event photo wall

![Preview](preview.png)

Use a QR code to collect event media on the organizer’s Yandex Disk.

[Русский](README.ru.md)

Python 3.12. Docker Compose is optional.

Run `python init_env.py` once. Edit the new `.env` locally. Keep it out of Git.

Set the Yandex OAuth client ID, secret and registered callback. Use test media only. Replace the privacy page before collecting uploads.

### Run with Docker Compose

```sh
docker compose build
docker compose up
```

http://localhost:3000 · Stop with `docker compose down`.

### Test without Docker

In a virtual environment after creating .env

```sh
python -m pip install -r requirements.lock
python -m pytest --ds=config.local_checks
```

Frontend check

```sh
cd frontend
npm ci
npx tsc --noEmit
```


## Release status

Initial open-source preview. Local checks passed. CI configuration is provided as a template. Production deployment and live external integrations have not been verified.

Dependency notice: Pillow 13.0.0 is affected by [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). No patched release was listed during review. The apps do not directly call ImageMath. Review updates before production deployment.
