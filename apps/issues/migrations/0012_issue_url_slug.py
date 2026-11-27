import re
import unicodedata
from django.db import migrations, models


def populate_issue_url_slugs(apps, schema_editor):
    Issue = apps.get_model('issues', 'Issue')
    used = set()
    for issue in Issue.objects.using(schema_editor.connection.alias).order_by('id').iterator():
        title = unicodedata.normalize('NFC', issue.title or '')
        title = re.sub(r'[\s_]+', ' ', title).strip()
        base = (title[:1].upper() + title[1:] if title else 'Issue').replace(' ', '_')
        slug = base
        suffix = 2
        while slug in used:
            slug = f'{base}~{suffix}'
            suffix += 1
        used.add(slug)
        Issue.objects.using(schema_editor.connection.alias).filter(pk=issue.pk).update(url_slug=slug)


class Migration(migrations.Migration):
    dependencies = [('issues', '0011_issue_mediawiki_page_and_project_auto_created')]

    operations = [
        migrations.AddField(
            model_name='issue', name='url_slug',
            field=models.CharField(blank=True, max_length=500, null=True, unique=True),
        ),
        migrations.RunPython(populate_issue_url_slugs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='issue', name='url_slug',
            field=models.CharField(blank=True, max_length=500, unique=True),
        ),
    ]
