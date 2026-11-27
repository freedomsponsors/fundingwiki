"""MediaWiki page operations for Issues, using the caller's existing MW session."""
import re
import logging

import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from django.utils import timezone

logger = logging.getLogger(__name__)


class PageTitleCollision(Exception):
    def __init__(self, page_id, title):
        self.page_id = page_id
        self.title = title
        super().__init__(title)


class PageAlreadyExists(Exception):
    pass


def significant_characters(text):
    return len(re.sub(r"\s", "", text or ""))


def _cookie_header(request):
    prefix = settings.MEDIAWIKI_COOKIE_PREFIX
    cookies = [(name, value) for name, value in request.COOKIES.items()
               if name.startswith(prefix)]
    if not cookies:
        raise ValidationError(_("Your MediaWiki session could not be verified."))
    return "; ".join(f"{name}={value}" for name, value in cookies)


def _api(request, params, *, post=False):
    headers = {"Cookie": _cookie_header(request), "Host": settings.MEDIAWIKI_API_HOST}
    try:
        response = (requests.post if post else requests.get)(
            settings.MEDIAWIKI_INTERNAL_API_URL, params=None if post else params,
            data=params if post else None, headers=headers,
            timeout=settings.MEDIAWIKI_API_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ValidationError(_("MediaWiki is temporarily unavailable. Please try again.")) from exc
    if "error" in payload:
        code = payload["error"].get("code")
        if code in ("articleexists", "pageexists"):
            raise PageAlreadyExists()
        if code in ("permissiondenied", "protectedpage", "readapidenied", "noedit"):
            raise ValidationError(_("MediaWiki did not allow this operation for your account."))
        raise ValidationError(_("MediaWiki could not complete this operation."))
    return payload


def create_issue_page(request, issue):
    """Create exactly once after an existing Issue is explicitly saved."""
    if issue.mediawiki_page_id:
        return issue
    if issue.visibility != "public" or significant_characters(issue.description) < 18:
        return issue

    # MediaWiki's own normalization resolves whitespace, underscores, Unicode,
    # capitalization and invalid title characters. Never associate an existing page.
    checked = _api(request, {
        "action": "query", "titles": issue.title, "prop": "info",
        "format": "json", "formatversion": 2,
    })
    page = checked.get("query", {}).get("pages", [{}])[0]
    if not page.get("missing"):
        raise PageTitleCollision(page.get('pageid'), page.get('title', issue.title))

    token_payload = _api(request, {
        "action": "query", "meta": "tokens", "type": "csrf",
        "format": "json", "formatversion": 2,
    })
    token = token_payload["query"]["tokens"]["csrftoken"]
    try:
        created = _api(request, {
            "action": "edit", "title": issue.title, "text": issue.description,
            "summary": _("Create page for Issue"), "createonly": 1, "token": token,
            "format": "json", "formatversion": 2,
        }, post=True)
    except PageAlreadyExists:
        checked = _api(request, {
            "action": "query", "titles": issue.title, "prop": "info",
            "format": "json", "formatversion": 2,
        })
        page = checked.get("query", {}).get("pages", [{}])[0]
        raise PageTitleCollision(page.get('pageid'), page.get('title', issue.title))
    result = created.get("edit", {})
    if result.get("result") != "Success":
        raise ValidationError(_("MediaWiki could not create the page."))
    issue.mediawiki_page_id = result.get("pageid")
    issue.mediawiki_revision_id = result.get("newrevid")
    issue.mediawiki_title = result.get("title") or issue.title
    issue.title = issue.mediawiki_title
    issue.save(update_fields=["mediawiki_page_id", "mediawiki_revision_id", "mediawiki_title", "title"])
    return issue


def synchronize_issue_page(page_id, force=False):
    """Refresh the Django text snapshot from the current MediaWiki revision."""
    from apps.issues.models import Issue

    issue = Issue.objects.filter(mediawiki_page_id=page_id).first()
    if issue is None:
        return False
    response = requests.get(
        settings.MEDIAWIKI_INTERNAL_API_URL,
        params={"action": "query", "pageids": page_id, "prop": "revisions|extracts",
                "rvprop": "ids", "rvlimit": 1, "explaintext": 1,
                "format": "json", "formatversion": 2},
        headers={"Host": settings.MEDIAWIKI_API_HOST},
        timeout=settings.MEDIAWIKI_API_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    pages = payload.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        return False
    page = pages[0]
    revision = page.get("revisions", [{}])[0]
    revision_id = revision.get("revid")
    title = page.get("title", issue.title)
    if not revision_id:
        return False
    if not force and issue.mediawiki_revision_id and revision_id <= issue.mediawiki_revision_id:
        if title != issue.title:
            issue.title = title
            issue.mediawiki_title = title
            issue.updatedDate = timezone.now()
            issue.save(update_fields=["title", "mediawiki_title", "updatedDate"])
            return True
        return False
    content = page.get("extract", "")
    issue.title = title
    issue.mediawiki_title = issue.title
    issue.description = content
    issue.mediawiki_revision_id = revision_id
    issue.updatedDate = timezone.now()
    issue.faiss_id = -1
    issue.save(update_fields=["title", "mediawiki_title", "description", "mediawiki_revision_id", "updatedDate", "faiss_id"])
    try:
        from apps.issues.services import faiss_services
        new_faiss_id = faiss_services.add_to_faiss(content)
        if new_faiss_id >= 0:
            issue.faiss_id = new_faiss_id
            issue.save(update_fields=["faiss_id"])
    except Exception:
        logger.exception("Failed to refresh the Issue search embedding for page %s", page_id)
    return True


def recent_changes(start_timestamp):
    params = {"action": "query", "list": "recentchanges",
              "rcstart": start_timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "rcdir": "newer", "rclimit": "max",
              "rcprop": "title|ids|timestamp|loginfo", "rctype": "edit|new|log",
              "format": "json", "formatversion": 2}
    result = []
    while True:
        response = requests.get(settings.MEDIAWIKI_INTERNAL_API_URL, params=params,
                                headers={"Host": settings.MEDIAWIKI_API_HOST},
                                timeout=settings.MEDIAWIKI_API_TIMEOUT)
        response.raise_for_status()
        payload = response.json()
        result.extend(payload.get("query", {}).get("recentchanges", []))
        continuation = payload.get("continue")
        if not continuation:
            break
        params.update(continuation)
    return result
