"""Example pytest-django tests for the /vueapi/ DRF surface.

Pattern for new endpoint tests:
  1. Arrange: seed the minimum domain state the endpoint touches (fixtures below).
  2. Act: hit the URL with `client`, JSON in / JSON out.
  3. Assert: response shape + side effects on the DB.

Any test that touches the DB must be marked with @pytest.mark.django_db.
"""
import pytest
from django.contrib.auth import get_user_model

from apps.mediawiki_auth.models import MWIdentity
from apps.issues.models import Issue, UserIssueVote


@pytest.fixture
def voter(db):
    return get_user_model().objects.create_user(username='voter', password='pw')


@pytest.fixture
def issue(db):
    item = Issue.newIssueSimple(content='self-host a forum')
    item.save()
    return item


@pytest.fixture
def logged_in_client(client, voter, monkeypatch):
    MWIdentity.objects.create(user=voter, mw_id=1234)
    monkeypatch.setattr(
        'apps.mediawiki_auth.middleware._userinfo',
        lambda cookie_header: {'id': 1234, 'name': voter.username, 'temp': False, 'groups': []},
    )
    client.cookies['mediawiki_session'] = 'test-session'
    return client


def test_up_vote_increments_score_and_records_vote(logged_in_client, voter, issue):
    response = logged_in_client.post(
        '/vueapi/issue_vote',
        data={'id': issue.id, 'vote_type': 'up'},
        content_type='application/json',
    )

    assert response.status_code == 200
    assert response.json() == {'result': 'success'}

    issue.refresh_from_db()
    assert issue.points == 1
    assert UserIssueVote.objects.filter(issue=issue, user=voter, voteType='UP').count() == 1


def test_up_cancel_reverses_previous_up_vote(logged_in_client, voter, issue):
    logged_in_client.post(
        '/vueapi/issue_vote',
        data={'id': issue.id, 'vote_type': 'up'},
        content_type='application/json',
    )

    response = logged_in_client.post(
        '/vueapi/issue_vote',
        data={'id': issue.id, 'vote_type': 'up_cancel'},
        content_type='application/json',
    )

    assert response.status_code == 200
    issue.refresh_from_db()
    assert issue.points == 0
    assert not UserIssueVote.objects.filter(issue=issue, user=voter, voteType='UP').exists()
