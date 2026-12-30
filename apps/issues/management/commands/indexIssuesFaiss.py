from django.core.management.base import BaseCommand

from apps.issues.models import Issue
from apps.issues.services import faiss_services


class Command(BaseCommand):

    help = "index issues in the database"

    def handle(self, *args, **kwargs):
        self.stdout.write('start to index issues...')

        indexed = 0
        for issue in Issue.objects.filter(faiss_id=-1).iterator():
            issue.faiss_id = faiss_services.add_to_faiss(issue.description)
            issue.save(update_fields=['faiss_id'])
            indexed += 1
            self.stdout.write(f'Successfully indexed issue {issue.id}, faiss_id: {issue.faiss_id}')

        if indexed == 0:
            self.stdout.write('no issues to index...')

        # faiss_services.add_to_faiss('Design an app where users can log and track the care of their plants. Include reminders for watering, sunlight needs, and potential problems.')
        # faiss_services.add_to_faiss('Design an app on ios platform')
        # faiss_services.add_to_faiss('apple')
        # faiss_services.add_to_faiss('banana')
        # faiss_services.add_to_faiss('orange')
        # faiss_services.add_to_faiss('phone')
