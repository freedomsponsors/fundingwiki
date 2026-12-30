from datetime import datetime, timedelta

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.issues.models import Issue, MediaWikiSyncState
from apps.issues.services.mediawiki_issues import recent_changes, synchronize_issue_page


class Command(BaseCommand):
    help = "Recover MediaWiki Issue edits and refresh the Django text snapshots."

    def add_arguments(self, parser):
        parser.add_argument('--rebuild', action='store_true', help='Refresh every associated Issue from its current page.')

    def handle(self, *args, **options):
        state, _ = MediaWikiSyncState.objects.get_or_create(key='recentchanges')
        try:
            if options['rebuild']:
                for page_id in Issue.objects.exclude(mediawiki_page_id__isnull=True).values_list('mediawiki_page_id', flat=True):
                    synchronize_issue_page(page_id, force=True)
                self.stdout.write(self.style.SUCCESS('Rebuilt linked Issue snapshots.'))
                return

            now = timezone.now()
            start = (state.watermark or now - timedelta(minutes=5)) - timedelta(minutes=1)
            changes = recent_changes(start)
            latest = state.watermark
            for change in changes:
                timestamp = datetime.fromisoformat(change['timestamp'].replace('Z', '+00:00'))
                if latest is None or timestamp > latest:
                    latest = timestamp
                page_id = change.get('pageid')
                if page_id and Issue.objects.filter(mediawiki_page_id=page_id).exists():
                    synchronize_issue_page(page_id)
            with transaction.atomic():
                state = MediaWikiSyncState.objects.select_for_update().get(pk=state.pk)
                state.watermark = max(filter(None, (state.watermark, latest, now if latest is None else None)))
                state.save(update_fields=['watermark', 'updated_at'])
            self.stdout.write(self.style.SUCCESS(f'Processed {len(changes)} MediaWiki changes.'))
        except (requests.RequestException, ValueError, KeyError) as exc:
            raise CommandError(f'MediaWiki synchronization failed: {exc}') from exc
