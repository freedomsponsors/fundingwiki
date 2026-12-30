from django.db import migrations, models


def populate_issue_projects(apps, schema_editor):
    Issue = apps.get_model('issues', 'Issue')
    db = schema_editor.connection.alias

    for issue in Issue.objects.using(db).exclude(project_id=None).iterator():
        issue.projects.add(issue.project_id)


class Migration(migrations.Migration):
    dependencies = [
        ('issues', '0012_issue_url_slug'),
    ]

    operations = [
        migrations.AddField(
            model_name='issue',
            name='projects',
            field=models.ManyToManyField(
                blank=True,
                related_name='issues',
                to='issues.project',
            ),
        ),
        migrations.RunPython(
            populate_issue_projects,
            migrations.RunPython.noop,
        ),
    ]
