from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from django.contrib.auth import get_user_model

from apps.issues.models import Issue
from apps.issues.services.mediawiki_issues import (
    PageTitleCollision, create_issue_page, significant_characters,
    synchronize_issue_page,
)
from apps.issues.utils.mediawiki_titles import canonical_title


def test_significant_characters_ignores_unicode_whitespace():
    assert significant_characters('a b\t\n\u2003c') == 3
    assert significant_characters('x' * 18) == 18


def test_title_urls_follow_mediawiki_space_underscore_and_hyphen_rules():
    assert canonical_title('  a   title_name  ') == 'A title name'
    assert canonical_title('a-title') == 'A-title'
    assert canonical_title('cafe\u0301') == 'Café'
    assert Issue(title='some_name - test').get_view_link() == '/issue/Some_name_-_test'


def test_issue_creation_does_not_create_a_mediawiki_page(db):
    issue = Issue.newIssueSimple('A sufficiently long description')
    issue.save()
    assert issue.mediawiki_page_id is None
    assert issue.mediawiki_revision_id is None


def test_create_issue_page_requires_public_existing_issue_and_18_significant_chars():
    request = SimpleNamespace(COOKIES={})
    private_issue = SimpleNamespace(mediawiki_page_id=None, visibility='private', description='x' * 30)
    short_issue = SimpleNamespace(mediawiki_page_id=None, visibility='public', description='x' * 17)
    with patch('apps.issues.services.mediawiki_issues._api') as api:
        assert create_issue_page(request, private_issue) is private_issue
        assert create_issue_page(request, short_issue) is short_issue
        api.assert_not_called()


def test_create_issue_page_uses_mediawiki_api_and_saves_page_and_revision():
    request = SimpleNamespace(COOKIES={'mediawiki_session': 'session'})
    issue = SimpleNamespace(
        id=5, title='some title', description='x' * 18, visibility='public',
        mediawiki_page_id=None, mediawiki_revision_id=None, mediawiki_title=None,
        save=lambda **kwargs: None,
    )
    responses = [
        {'query': {'pages': [{'missing': True}]}},
        {'query': {'tokens': {'csrftoken': 'token'}}},
        {'edit': {'result': 'Success', 'pageid': 42, 'newrevid': 88, 'title': 'Some title'}},
    ]
    with patch('apps.issues.services.mediawiki_issues._api', side_effect=responses) as api:
        create_issue_page(request, issue)
    assert issue.mediawiki_page_id == 42
    assert issue.mediawiki_revision_id == 88
    assert issue.title == issue.mediawiki_title == 'Some title'
    assert api.call_count == 3


def test_existing_normalized_mediawiki_title_is_reported_as_collision():
    issue = SimpleNamespace(mediawiki_page_id=None, visibility='public',
                            description='x' * 18, title='new issue')
    with patch('apps.issues.services.mediawiki_issues._api', return_value={
            'query': {'pages': [{'pageid': 91, 'title': 'New issue'}]}}):
        with pytest.raises(PageTitleCollision) as collision:
            create_issue_page(SimpleNamespace(COOKIES={'mediawiki_session': 's'}), issue)
    assert collision.value.page_id == 91


@pytest.mark.django_db
def test_mediawiki_revision_updates_plain_text_and_revision_id():
    issue = Issue.newIssueSimple('Old description')
    issue.save()
    issue.mediawiki_page_id = 12
    issue.mediawiki_revision_id = 3
    issue.save(update_fields=['mediawiki_page_id', 'mediawiki_revision_id'])
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {'query': {'pages': [{
        'title': 'Updated title', 'extract': 'Plain text from MediaWiki',
        'revisions': [{'revid': 4}],
    }]}}
    with patch('apps.issues.services.mediawiki_issues.requests.get', return_value=response), \
         patch('apps.issues.services.faiss_services.add_to_faiss', return_value=17):
        assert synchronize_issue_page(12) is True
        assert synchronize_issue_page(12) is False
    issue.refresh_from_db()
    assert issue.title == 'Updated title'
    assert issue.description == 'Plain text from MediaWiki'
    assert issue.mediawiki_revision_id == 4
    assert issue.faiss_id == 17


@pytest.mark.django_db
def test_move_updates_title_even_when_revision_id_is_unchanged():
    issue = Issue.newIssueSimple('Old description')
    issue.save()
    issue.title = 'Old title'
    issue.description = 'Old description'
    issue.mediawiki_page_id = 13
    issue.mediawiki_revision_id = 8
    issue.save(update_fields=['title', 'mediawiki_page_id', 'mediawiki_revision_id'])
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {'query': {'pages': [{
        'title': 'New title', 'extract': 'Old description', 'revisions': [{'revid': 8}],
    }]}}
    with patch('apps.issues.services.mediawiki_issues.requests.get', return_value=response):
        assert synchronize_issue_page(13) is True
    issue.refresh_from_db()
    assert issue.title == 'New title'
    assert issue.description == 'Old description'


@pytest.mark.django_db
def test_orphan_issue_gets_an_auto_created_project():
    from apps.issues.services.issue_services import _buildIssueFromDictionary

    user = get_user_model().objects.create_user(username='issue-author')
    issue = _buildIssueFromDictionary({
        'noProject': '1', 'trackerURL': '', 'project_id': '',
        'title': 'A distinct issue title', 'description': 'Initial description',
        'language': 'en', 'tags': '',
    }, user)
    assert issue.project.name == issue.title
    assert issue.project.auto_created is True


@pytest.mark.django_db
def test_duplicate_issue_titles_get_distinct_title_based_urls():
    first = Issue.newIssueSimple('Same short title')
    first.save()
    second = Issue.newIssueSimple('Same short title')
    second.save()

    assert first.get_view_link() == '/issue/Same_short_title'
    assert second.get_view_link() == '/issue/Same_short_title~2'
