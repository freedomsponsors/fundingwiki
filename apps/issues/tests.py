"""Example pytest-django tests for the /vueapi/ DRF surface.

Pattern for new endpoint tests:
  1. Arrange: seed the minimum domain state the endpoint touches (fixtures below).
  2. Act: hit the URL with `client`, JSON in / JSON out.
  3. Assert: response shape + side effects on the DB.

Any test that touches the DB must be marked with @pytest.mark.django_db.
"""
import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings

from apps.mediawiki_auth.models import MWIdentity
from apps.issues.models import Issue, UserInfo, UserIssueVote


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


@override_settings(MEDIAWIKI_SYNC_SECRET='test-sync-secret', ALLOWED_HOSTS=['testserver', 'app'])
def test_mediawiki_event_accepts_valid_hmac(client):
    body = json.dumps({'page_id': 0, 'revision_id': 1, 'operation': 'edit'}).encode()
    signature = hmac.new(b'test-sync-secret', body, hashlib.sha256).hexdigest()
    with patch('apps.issues.services.mediawiki_issues.synchronize_issue_page') as sync:
        response = client.post(
            '/integrations/mediawiki/issue-event', data=body,
            content_type='application/json', HTTP_X_MEDIAWIKI_SIGNATURE=signature,
        )
    assert response.status_code == 200
    assert response.json() == {'result': 'accepted'}
    sync.assert_called_once_with(0)


@override_settings(MEDIAWIKI_SYNC_SECRET='test-sync-secret', ALLOWED_HOSTS=['testserver', 'app'])
def test_mediawiki_event_rejects_invalid_hmac(client):
    body = json.dumps({'page_id': 0, 'revision_id': 1, 'operation': 'edit'}).encode()
    response = client.post(
        '/integrations/mediawiki/issue-event', data=body,
        content_type='application/json', HTTP_X_MEDIAWIKI_SIGNATURE='invalid',
    )
    assert response.status_code == 401


def test_vue_issue_api_returns_canonical_link_and_owner_edit_link(logged_in_client, voter, issue):
    issue.createdByUser = voter
    issue.save(update_fields=['createdByUser'])

    response = logged_in_client.get('/vueapi/get_issue_by_id', {'id': issue.id})

    assert response.status_code == 200
    assert response.json()['issue_link'] == issue.get_view_link()
    assert response.json()['edit_link'] == f'/issue/edit/{issue.id}'


def test_vue_issue_api_uses_mediawiki_edit_url_for_linked_issue(logged_in_client, voter, issue):
    issue.createdByUser = voter
    issue.mediawiki_page_id = 456
    issue.mediawiki_title = 'Example title'
    issue.save(update_fields=['createdByUser', 'mediawiki_page_id', 'mediawiki_title'])

    with override_settings(MEDIAWIKI_SERVER_URL='https://wiki.example'):
        response = logged_in_client.get('/vueapi/get_issue_by_id', {'id': issue.id})

    assert response.status_code == 200
    assert response.json()['edit_link'] == (
        'https://wiki.example/w/index.php?curid=456&veaction=edit'
    )


def test_vue_issue_api_hides_edit_link_from_other_users(client, voter, issue):
    issue.createdByUser = voter
    issue.save(update_fields=['createdByUser'])

    response = client.get('/vueapi/get_issue_by_id', {'id': issue.id})

    assert response.status_code == 200
    assert response.json()['edit_link'] is None


def test_issue_edit_route_serves_vue_app(logged_in_client, voter, issue):
    issue.createdByUser = voter
    issue.save(update_fields=['createdByUser'])

    response = logged_in_client.get(f'/issue/edit/{issue.id}')

    assert response.status_code == 200
    assert b'/assets/index-' in response.content


def test_get_user_info_handles_legacy_duplicate_profiles(voter):
    older = UserInfo.newUserInfo(voter)
    older.save()
    newer = UserInfo.newUserInfo(voter)
    newer.preferred_language_code = 'es'
    newer.date_last_updated = older.date_last_updated + timedelta(seconds=1)
    newer.save()

    assert voter.getUserInfo().pk == newer.pk
    assert voter.getUserInfo().preferred_language_code == 'es'


def test_vue_edit_api_saves_short_issue_without_creating_mediawiki_page(
        logged_in_client, voter, issue, monkeypatch):
    issue.createdByUser = voter
    issue.save(update_fields=['createdByUser'])
    monkeypatch.setattr('apps.issues.services.faiss_services.add_to_faiss', lambda text: -1)
    with patch('apps.issues.services.mediawiki_issues.create_issue_page') as create_page:
        response = logged_in_client.post(
            '/vueapi/issues',
            data={
                'id': issue.id,
                'title': 'Updated short title',
                'issue_content': 'short text',
                'visibility': 'public',
                'tags': [],
            },
            content_type='application/json',
        )

    assert response.status_code == 200
    assert response.json()['result'] == 'ok'
    assert response.json()['redirect_url'].startswith('/issue/Updated_short_title')
    create_page.assert_called_once()
    issue.refresh_from_db()
    assert issue.title == 'Updated short title'
    assert issue.description == 'short text'
    assert issue.mediawiki_page_id is None
