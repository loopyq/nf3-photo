# NF3 Photo — Open-source event photo wall

**Collect photos and videos from everyone at an event through a single QR code, with media stored in the organizer's Yandex Disk.**

[Русская документация](README.ru.md) · [Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/loopyq/nf3-photo/issues) · [Security](SECURITY.md)

![NF3 Photo interface preview using sample data](preview.png)

## Why NF3 Photo?

Photos from weddings, meetups, conferences and other gatherings often end up scattered across individual phones and messaging chats. NF3 Photo provides a shared upload link and gallery, so organizers can collect different perspectives in one place without asking every guest to create an account or install an app.

The application is intended for self-hosting. It uses the organizer's own Yandex Disk account rather than requiring a separate permanent media storage service.

## How it works

1. **Organizer:** sign in with Yandex OAuth and create an event from the dashboard. The application creates a corresponding folder on Yandex Disk.
2. **Share:** download the event QR code or copy the guest link to share with attendees.
3. **Guests:** scan the QR code using a phone, open the event page in a browser and select photos or videos. An optional nickname and upload progress are available.
4. **Gallery:** guests can browse completed uploads from other attendees; the gallery refreshes periodically. Organizers can review uploads from their dashboard.
5. **Close the event:** disable new uploads when the event ends. Previously uploaded media remain available through the event link. Organizers can also request a share link for the Disk folder, subject to provider permissions.

## Features

| For organizers | For guests |
| --- | --- |
| Yandex OAuth sign-in | Browser-based access without an account |
| Event creation and management | Photos and videos, including multiple file selection |
| Unique guest links and QR codes | Optional nickname and upload progress |
| Upload status and media previews | Shared gallery with photo and video viewing |
| Enable or disable new submissions | Gallery remains available after uploads are closed |

Additional capabilities include storage quota reporting when supported by the provider, configurable backend upload limits (500 MB by default), request rate limiting, and optional server-side CAPTCHA verification.

**Privacy note:** guest pages and their galleries are accessible to anyone with the event link. Closing uploads does not make the gallery private. Deleting an event also deletes its associated Disk folder and media; back up anything you want to keep first.

## Architecture

```mermaid
flowchart LR
    O[Organizer] --> W[Next.js web app]
    G[Guest browser] --> W
    W --> A[Django REST API]
    A --> P[(PostgreSQL: events and metadata)]
    A --> R[(Redis)]
    A --> Y[(Yandex Disk: media files)]
    A --- C[Celery worker]
    C --> R
    C --> P
```

- **Frontend:** Next.js, React, TypeScript, Tailwind CSS. The current user interface is primarily in Russian.
- **Backend:** Python 3.12, Django and Django REST Framework.
- **Data:** PostgreSQL stores organizer, event and upload records; Redis supports caching, rate limits and background task coordination.
- **Background jobs:** Celery includes maintenance tasks for expiring tokens and stuck uploads.
- **Media:** Yandex Disk stores the media files. The backend relays uploads and proxies previews to avoid exposing organizer OAuth tokens to guests; temporary upload files may be used during requests.

## Getting started

### Prerequisites

- Git and Docker with the Compose plugin for the containerized development environment.
- Python 3.12 for generating configuration.
- Your own Yandex OAuth application and test account for trying the actual storage integration.

```sh
git clone https://github.com/loopyq/nf3-photo.git
cd nf3-photo
python init_env.py
```

The script generates a local `.env` from `.env.example` with fresh secrets. Run it once; it does not overwrite existing configuration.

Edit `.env` and set your own OAuth client ID, secret and registered callback URL. The example uses a localhost development origin. Never commit `.env` or real credentials.

| Setting | Purpose |
| --- | --- |
| `YANDEX_OAUTH_CLIENT_ID`, `YANDEX_OAUTH_CLIENT_SECRET` | Your OAuth application credentials |
| `YANDEX_OAUTH_REDIRECT_URI` | Callback registered with the OAuth provider |
| `PUBLIC_ORIGIN` | Base URL used to construct event links |
| `DJANGO_SECRET_KEY`, `TOKEN_ENCRYPTION_KEY` | Application and token protection |
| `DB_*`, `REDIS_URL` | Database and cache connections |

### Start the development stack

```sh
docker compose build
docker compose up
```

Open [http://localhost:3000](http://localhost:3000) in your browser. The Compose file defines the web app, API, PostgreSQL, Redis and worker. The API is bound to localhost on port 8000.

Stop the stack with `docker compose down`.

This is a development setup, not a production deployment recipe. Use synthetic media for initial experiments. Before accepting real uploads, configure HTTPS, secrets, access controls, resource limits and a privacy notice appropriate to your deployment.

## Development and testing

Backend checks can be run without Docker or external service credentials using a virtual environment and the local test settings (SQLite, local-memory cache and in-memory Celery configuration). Generate `.env` first if you have not done so.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pytest --ds=config.local_checks
```

Frontend type check (Node.js 22 recommended, as in the frontend Dockerfile):

```sh
cd frontend
npm ci
npx tsc --noEmit
```

The initial public snapshot passed **42 backend tests** under local test settings and the TypeScript type check. These are local results, not a guarantee of production readiness. CI is provided as a [template](.github/ci-template/checks.yml), not an active workflow.

## Project structure

| Path | Responsibility |
| --- | --- |
| `apps/accounts/` | Organizer authentication, OAuth and token handling |
| `apps/events/` | Event management, QR codes and storage folders |
| `apps/uploads/` | Upload relay, media metadata, gallery and storage provider |
| `config/` | Django settings, routing and Celery configuration |
| `frontend/` | Web pages, dashboard and guest upload/gallery UI |
| `compose.yaml` | Local development services |

## Roadmap — proposed next steps

- Verify clean installations and live OAuth/storage flows with a dedicated test account.
- Improve abuse prevention, privacy controls and production deployment documentation.
- Activate automated checks after dependency and workflow review.
- Expand language support and accessibility of the guest experience.
- Improve documentation, sample data and reproducible bug reports for contributors.

These are proposed improvements, not completed features or release promises.

## Contributing

Issues and focused pull requests are welcome. Good starting points include documentation, localization, accessible mobile interactions and regression tests. See [CONTRIBUTING.md](CONTRIBUTING.md) before submitting code. Please use synthetic examples rather than real event photos, personal data or credentials.

## Status and security

**Initial open-source preview.** Production deployment, live external integrations and the full Docker build have not been verified for this public snapshot.

Dependency notice: Pillow 13.0.0 is affected by [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). No patched release was listed during the earlier review. The apps do not directly call ImageMath. Review updates before production deployment.

For vulnerabilities, follow [SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE).
