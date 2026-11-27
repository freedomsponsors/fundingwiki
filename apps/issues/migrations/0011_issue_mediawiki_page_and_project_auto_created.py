from django.db import migrations, models
from django.db.models import deletion


class Migration(migrations.Migration):
    dependencies = [
        ('issues', '0010_issue_mw_author_issuecomment_mw_author_and_more'),
        ('mediawiki_auth', '0003_mwidentity_temporary_name'),
    ]

    operations = [
        migrations.AlterField(
            model_name='project',
            name='name',
            field=models.CharField(max_length=400, unique=True),
        ),
        migrations.AddField(
            model_name='project',
            name='auto_created',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='issue',
            name='mediawiki_page_id',
            field=models.PositiveBigIntegerField(blank=True, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='issue',
            name='mediawiki_revision_id',
            field=models.PositiveBigIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='issue',
            name='mediawiki_title',
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='issue',
            name='redirectto_issue',
            field=models.ForeignKey(blank=True, null=True, on_delete=deletion.SET_NULL, related_name='merged_issues', to='issues.issue'),
        ),
        migrations.CreateModel(
            name='MediaWikiSyncState',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=32, unique=True)),
                ('watermark', models.DateTimeField(blank=True, null=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
