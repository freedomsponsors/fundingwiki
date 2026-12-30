# MediaWiki Issue integration deployment

## Configuration

Set the same random secret as `MEDIAWIKI_SYNC_SECRET` in the Django `.env.production`
file and the MediaWiki compose `.env` file. Set
`DJANGO_MEDIAWIKI_EVENT_URL` if the app is not reachable as `http://app:8000` on
the shared `fundingwiki_mediawiki_net` network. Keep the secret out of source
control.

Build the Django image with `Dockerfile.sso`, then build and restart the
MediaWiki image so the independent `FundingWikiIssues` extension is installed.
From the Django repository:

```sh
docker build -f Dockerfile.sso -t fundingwiki-app:latest .
docker compose -f docker-compose.prod.yml up -d app
```

From the `mediawiki` directory:

```sh
docker compose build mediawiki
docker compose up -d mediawiki
```

The extension uses MediaWiki's post-save and post-move hooks and does not patch
MediaWiki core.

Run database migrations before serving traffic:

```sh
docker compose -f docker-compose.prod.yml exec app python manage.py migrate
docker compose -f docker-compose.prod.yml exec app pytest -q apps/issues/test_mediawiki_integration.py apps/mediawiki_auth/tests.py
```

## Recovery schedule

The Django command uses MediaWiki `RecentChanges` with a short overlap and
revision checks, so it is safe to rerun. Schedule it on the Docker host every
few minutes (adjust the repository path to the deployment):

```cron
*/5 * * * * cd /path/to/fundingwiki && docker compose -f docker-compose.prod.yml exec -T app python manage.py sync_mediawiki_issues >> /var/log/fundingwiki-mediawiki-sync.log 2>&1
```

To rebuild every linked Issue's text snapshot from its current MediaWiki page:

```sh
docker compose -f docker-compose.prod.yml exec app python manage.py sync_mediawiki_issues --rebuild
```

The synchronizer stores MediaWiki's plain-text extract in `Issue.description`,
the latest revision ID, and refreshes the existing FAISS search embedding. The
page ID remains the unique link even after a page move.
