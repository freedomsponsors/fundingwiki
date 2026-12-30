from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('mediawiki_auth', '0002_mwuser')]

    operations = [
        migrations.AlterField(
            model_name='mwidentity', name='mw_id',
            field=models.BigIntegerField(blank=True, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='mwidentity', name='mw_name',
            field=models.CharField(blank=True, max_length=255, null=True, unique=True),
        ),
    ]
