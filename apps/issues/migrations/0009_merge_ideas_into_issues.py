from django.db import migrations
import django.db.models.deletion
from django.conf import settings
from django.db import models


def merge_ideas(apps, schema_editor):
    Ideas = apps.get_model("issues", "Ideas")
    UserIdeaVote = apps.get_model("issues", "UserIdeaVote")
    Issue = apps.get_model("issues", "Issue")
    UserIssueVote = apps.get_model("issues", "UserIssueVote")
    db = schema_editor.connection.alias

    issue_ids = {}
    for old in Ideas.objects.using(db).all().iterator():
        content = old.content or ""
        issue = Issue.objects.using(db).create(
            title=content[:400],
            description=content,
            createdByUser_id=old.createdByUser_id,
            creationDate=old.date_created,
            updatedDate=None,
            is_feedback=False,
            is_sponsored=False,
            status="open",
            points=old.point,
            faiss_id=old.faiss_id,
            issue_from=old.idea_from,
        )
        issue_ids[old.pk] = issue.pk

    for old_vote in UserIdeaVote.objects.using(db).all().iterator():
        issue_id = issue_ids.get(old_vote.idea_id)
        if issue_id is not None:
            UserIssueVote.objects.using(db).create(
                issue_id=issue_id,
                user_id=old_vote.user_id,
                voteCreated=old_vote.voteCreated,
                voteType=old_vote.voteType,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("issues", "0008_alter_techsolutioncomment_creationdate"),
    ]

    operations = [
        migrations.AlterField(
            model_name="issue",
            name="createdByUser",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.DO_NOTHING,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(merge_ideas),
        migrations.DeleteModel(name="UserIdeaVote"),
        migrations.DeleteModel(name="Ideas"),
    ]
