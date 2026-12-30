import logging
import traceback
import re
import hashlib
import hmac
import json
from django.conf import settings
from urllib.parse import unquote
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.views.decorators.cache import never_cache
from apps.issues.templatetags.pagination import pagina
from apps.issues.utils.mediawiki_titles import title_key
from apps.issues.services.mediawiki_issues import PageTitleCollision
from django.contrib.auth.decorators import login_required
from django.contrib.syndication.views import Feed
from django.contrib import messages
from django.http import HttpResponse
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.shortcuts import redirect, render, get_object_or_404
from django.template import RequestContext
from apps.issues.decorators import only_post
from apps.issues.models import *
from apps.issues.services import issue_services, watch_services, paypal_services, mail_services, language_services, tag_services
from apps.issues.views import paypal_views, bitcoin_views, HOME_CRUMB
# from frespo_currencies import currency_service
from taggit.models import Tag


logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def mediawiki_issue_event(request):
    secret = getattr(settings, 'MEDIAWIKI_SYNC_SECRET', '')
    signature = request.headers.get('X-MediaWiki-Signature', '')
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest() if secret else ''
    if not secret or not hmac.compare_digest(signature, expected):
        return JsonResponse({'error': 'unauthorized'}, status=401)
    try:
        event = json.loads(request.body)
        page_id = int(event['page_id'])
        operation = event['operation']
        if operation not in ('edit', 'move', 'new'):
            return JsonResponse({'error': 'unsupported operation'}, status=400)
        from apps.issues.services.mediawiki_issues import synchronize_issue_page
        synchronize_issue_page(page_id)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'invalid event'}, status=400)
    except Exception:
        logger.exception('MediaWiki Issue synchronization failed')
        return JsonResponse({'error': 'temporary failure'}, status=503)
    return JsonResponse({'result': 'accepted'})

__author__ = 'tony'


@login_required
@only_post
def addIssue(request):
    offer = issue_services.sponsor_new_issue(request.POST, request.user)
    watch_services.watch_issue(request.user, offer.issue.id, Watch.SPONSORED)
    ActionLog.log_sponsor(offer)
    #import ipdb;
    #ipdb.set_trace()
    return redirect(offer.issue.get_view_link() + '?alert=SPONSOR')


@login_required
@only_post
def kickstartIssue(request):
    post_data = request.POST.copy()
    logger.info(post_data)

    if post_data['project_name'] and not post_data['project_id']:
        del post_data['noProject']
        project = None
        found_projects = Project.objects.filter(name=post_data['project_name'])
        if found_projects.count() >= 1:
            project = found_projects[0]
        else:
            project = Project.newProject(post_data['project_name'], request.user, '', '')
            project.save()
        post_data['project_id'] = project.id
        logger.info('new project added' + str(project.id))

    logger.info('cccc')
    logger.info(post_data)

    issue = issue_services.kickstart_new_issue(post_data, request.user)
    watch_services.watch_issue(request.user, issue.id, Watch.CREATED)
    ActionLog.log_propose(issue=issue, user=request.user)

    return redirect(issue.get_view_link() + '?alert=KICKSTART')


@login_required
@only_post
def abortSolution(request):
    solution_id = int(request.POST['solution_id'])
    comment_content = request.POST['comment']
    solution, comment = issue_services.abort_existing_solution(solution_id, comment_content, request.user)
    ActionLog.log_abort_work(solution=solution, issue_comment=comment)
    return redirect(solution.issue.get_view_link())


@login_required
@only_post
def addSolution(request):
    """Start working on this issue"""
    issue_id = int(request.POST['issue_id'])
    comment_content = request.POST['comment']
    accepting_payments = 'accept_payments' in request.POST
    solution, comment = issue_services.add_solution_to_existing_issue(issue_id, comment_content, accepting_payments, request.user)
    watch_services.watch_issue(request.user, solution.issue.id, Watch.STARTED_WORKING)
    ActionLog.log_start_work(solution=solution, issue_comment=comment)
    need_bitcoin_address = _need_to_set_bitcoin_address(request.user, solution.issue)
    need_verify_paypal = _need_to_verify_paypal_account(request.user, solution.issue)
    if need_bitcoin_address:
        msg = """You just began working on an issue with a Bitcoin offer.
You need to configure a Bitcoin address on your user profile, otherwise the sponsor will not be able to pay his offer to you.
You can set your bitcoin address in your 'edit profile' page."""
        messages.error(request, msg)
    if need_verify_paypal:
        msg = """You just began working on an issue with an offer in USD.
FS has detected that the email '%s' is not associated with a verified Paypal account.
You need to have a verified Paypal account before you can receive payments through Paypal.""" % request.user.getUserInfo().paypalEmail
        messages.error(request, msg)
    return redirect(solution.issue.get_view_link())


def _need_to_set_bitcoin_address(user, issue):
    if user.getUserInfo().bitcoin_receive_address:
        return False
    for offer in issue.getOffers():
        if offer.currency == 'BTC':
            return True
    return False


def _need_to_verify_paypal_account(user, issue):
    paypal_verified = paypal_services.accepts_paypal_payments(user)
    if paypal_verified:
        return False
    for offer in issue.getOffers():
        if offer.currency == 'USD':
            return True
    return False


@login_required
@only_post
def editOffer(request):
    offer_id = int(request.POST['offer_id'])
    offer = Offer.objects.get(pk=offer_id)
    old_json = offer.to_json()
    offer = issue_services.change_existing_offer(offer_id, request.POST, request.user)
    ActionLog.log_change_offer(offer=offer, user=request.user, old_json=old_json)
    return redirect(offer.issue.get_view_link())

#@never_cache  # TODO remove? throws error because return value is not compatible with django caching
def _listIssues(request):
    project_id = request.GET.get('project_id')
    project_name = request.GET.get('project_name')
    language = request.GET.get('language', '')
    search_terms = request.GET.get('s')
    operation = request.GET.get('operation', '')
    other_filter = request.GET.get('other_filter', '')
    no_proposals = request.GET.get('no_proposals', '')
    has_sponsors = request.GET.get('has_sponsors', '')
    tag = request.GET.get('tag', '')
    tags = request.GET.get('tags', '')
    sortby = request.GET.get('sortby', '')
    asc = request.GET.get('asc', '') == 'True'

    is_sponsored = None
    if operation == 'SPONSOR':
        is_sponsored = True
    elif operation == 'KICKSTART':
        is_sponsored = False
    #issues = issue_services.search_issues(project_id, project_name, search_terms, is_sponsored, sortby, asc, other_filter)
    #return issues
    return issue_services.search_issues(project_id, project_name, search_terms,
                                        is_sponsored, sortby, asc, other_filter,
                                        language=language,
                                        no_proposals=no_proposals,
                                        has_sponsors=has_sponsors,
                                        tag_filter=tags
                                        )

@never_cache
# def listIssues(request, tag_slug=None):
#     project_id = request.GET.get('project_id')
#     project_name = request.GET.get('project_name')
#     search_terms = request.GET.get('s')
#     operation = request.GET.get('operation', '')
#     sortby = request.GET.get('sortby', '')
#     asc = request.GET.get('asc', '')
#
#     issues = None  # Inicializamos issues para asegurar un flujo claro
#
#     if tag_slug:
#         tag = get_object_or_404(Tag, slug=tag_slug)
#         issues = Issue.objects.filter(tags__slug=tag_slug)
#         #issues = issues.filter(tags__slug=tag_slug)  # Cambiar el filtro por el correcto
#
#     else:
#         issues = _listIssues(request)
#
#     # Redirect if only result 1 issue
#     _issues = _listIssues(request)
#     if isinstance(_issues, Issue):
#         issue = _issues
#         return redirect(issue.get_view_link())
#     if _issues.count() == 1:
#         issue = _issues[0]
#         return redirect(issue.get_view_link())
#
#     paginated_issues = pagina(request, _issues)
#     #issues = pagina(request, _issues)
#
#     return render(request, 'issues/issue_list.html', {
#           'issues': paginated_issues,
#           's': search_terms,
#           'project_id': project_id,
#           'project_name': project_name,
#           'operation': operation,
#           'sortby': sortby,
#           'asc': asc,
#           'sortable': True,
#           'tag': tag if tag_slug else None,
#       })
def listIssues(request, tag_slug=None):
    # print request.COOKIES['oldpage']
    if not ('oldpage' in request.COOKIES and request.COOKIES['oldpage'] == '1'):
        return redirect('/issues')

    project_id = request.GET.get('project_id')
    project_name = request.GET.get('project_name')
    search_terms = request.GET.get('s')
    operation = request.GET.get('operation', '')
    sortby = request.GET.get('sortby', '')
    asc = request.GET.get('asc', '')

    # tag = None  # Optional: Initialized `tag` to avoid errors
    # if tag_slug:
    #     tag = get_object_or_404(Tag, slug=tag_slug)
    # elif 'tag' in request.GET:
    #     tag_slug = request.GET.get('tag')
    #     tag = get_object_or_404(Tag, slug=tag_slug)

    # if tag:
    #     issues = Issue.objects.filter(tags__slug=tag_slug)
    # else:
    issues = _listIssues(request)

    # Redirect when only 1 result
    if issues.count() == 1:
        return redirect(issues[0].get_view_link())

    # Paginate final results
    paginated_issues = pagina(request, issues)

    return render(request, 'issues/issue_list.html', {
          'issues': paginated_issues,
          's': search_terms,
          'project_id': project_id,
          'project_name': project_name,
          'operation': operation,
          'sortby': sortby,
          'asc': asc,
          'sortable': True,
          'tag': request.GET.get('tag', ''),
      })


def issue_search(request):
    if 'oldpage' in request.COOKIES and request.COOKIES['oldpage'] == '1':
        return redirect('/search/')

    project_id = request.GET.get('project_id')
    project_name = request.GET.get('project_name')
    search_terms = request.GET.get('s')
    operation = request.GET.get('operation', '')
    sortby = request.GET.get('sortby', '')
    asc = request.GET.get('asc', '')

    issues = _listIssues(request)

    # Redirect when only 1 result
    # if issues.count() == 1:
    #     return redirect(issues[0].get_view_link())

    # Paginate final results
    paginated_issues = pagina(request, issues)

    # issue tags
    user_language = request.user.getUserLanguage()
    for item in paginated_issues:
        item.issueTagsList = tag_services.getIssueTagsForLanguage(item.id, user_language)

    return render(request, 'issues/issue_search.html', {
        'issues_count': issues.count(),
        'issues': paginated_issues,
        'language_list': issue_services.get_all_issue_languages(),
        's': search_terms,
        'project_id': project_id,
        'project_name': project_name,
        'operation': operation,
        'related_tags': issue_services.get_related_tags_multilingual(issues, user_language),
        'sortby': sortby,
        'asc': asc,
        'sortable': True,
        'tag_selected_init': request.GET.get('tags', ''),
    })


def issue_search_vue(request):
    if 'oldpage' in request.COOKIES and request.COOKIES['oldpage'] == '1':
        return redirect('/search/')

    project_id = request.GET.get('project_id')
    project_name = request.GET.get('project_name')
    search_terms = request.GET.get('s')
    operation = request.GET.get('operation', '')
    sortby = request.GET.get('sortby', '')
    asc = request.GET.get('asc', '')

    issues = _listIssues(request)

    # Redirect when only 1 result
    # if issues.count() == 1:
    #     return redirect(issues[0].get_view_link())

    # Paginate final results
    # paginated_issues = pagina(request, issues)

    # issue tags
    user_language = request.user.getUserLanguage()
    # for item in paginated_issues:
    #     item.issueTagsList = tag_services.getIssueTagsForLanguage(item.id, user_language)

    return render(request, 'issues/issue_search_vue.html', {
        'issues_count': issues.count(),
        # 'issues': paginated_issues,
        'issues': list(issues.values()),
        'language_list': issue_services.get_all_issue_languages(),
        's': search_terms,
        'project_id': project_id,
        'project_name': project_name,
        'operation': operation,
        'related_tags': issue_services.get_related_tags_multilingual(issues, user_language),
        'sortby': sortby,
        'asc': asc,
        'sortable': True,
        'tag_selected_init': request.GET.get('tags', ''),
    })


def issue_search_language(request):
    if 'oldpage' in request.COOKIES and request.COOKIES['oldpage'] == '1':
        return redirect('/search/')

    project_id = request.GET.get('project_id')
    project_name = request.GET.get('project_name')
    search_terms = request.GET.get('s')
    operation = request.GET.get('operation', '')
    sortby = request.GET.get('sortby', '')
    asc = request.GET.get('asc', '')

    issues = _listIssues(request)

    # Redirect when only 1 result
    # if issues.count() == 1:
    #     return redirect(issues[0].get_view_link())

    # Paginate final results
    # paginated_issues = pagina(request, issues)

    # issue tags
    user_language = request.user.getUserLanguage()
    # for item in paginated_issues:
    #     item.issueTagsList = tag_services.getIssueTagsForLanguage(item.id, user_language)

    return render(request, 'issues/issue_search_vue_language.html', {
        'issues_count': issues.count(),
        # 'issues': paginated_issues,
        'issues': list(issues.values()),
        'language_list': issue_services.get_all_issue_languages(),
        's': search_terms,
        'project_id': project_id,
        'project_name': project_name,
        'operation': operation,
        'related_tags': issue_services.get_related_tags_multilingual(issues, user_language),
        'sortby': sortby,
        'asc': asc,
        'sortable': True,
        'tag_selected_init': request.GET.get('tags', ''),
    })



def listIssuesFeed(request):
    feed_class = LatestIssuesFeed()
    return feed_class(request)


class LatestIssuesFeed(Feed):
    title = "FreedomSponsors.org issues"
    link = "/issue/rss"
    description = "Lastest updated FreedomSponsors.org issues."

    def get_object(self, request, *args, **kwargs):
        self._request = request
        return None

    def items(self, obj):
        return _listIssues(self._request)[:20]

    def item_title(self, item):
        return u'(%s) %s' % (item.project, item.title)

    def item_author_name(self, item):
        return item.createdByUser.username

    def item_description(self, item):
        return item.description

    def item_link(self, item):
        return item.get_view_link()

    def item_pubdate(self, item):
        return item.creationDate


@login_required
def myissues(request):
    if(request.user.is_authenticated and request.user.getUserInfo() == None):
        return redirect('editUserForm')
    _issues = request.user.getWatchedIssues()
    issues = pagina(request, _issues)
    return render(request, 'issues/myissues.html', {'issues':issues})


@login_required
@only_post
def resolveSolution(request):
    solution_id = int(request.POST['solution_id'])
    comment_content = request.POST['comment']
    solution, comment = issue_services.resolve_existing_solution(solution_id, comment_content, request.user)
    ActionLog.log_resolve(solution=solution, issue_comment=comment)
    return redirect(solution.issue.get_view_link())


@login_required
@only_post
def revokeOffer(request):
    offer_id = int(request.POST['offer_id'])
    comment_content = request.POST['comment']
    offer, comment = issue_services.revoke_existing_offer(offer_id, comment_content, request.user)
    ActionLog.log_revoke(offer=offer, user=request.user, issue_comment=comment)
    return redirect(offer.issue.get_view_link())


@login_required
@only_post
def sponsorIssue(request):
    issue_id = int(request.POST['issue_id'])

    issue = Issue.objects.get(pk=issue_id)
    offer = issue_services.sponsor_existing_issue(issue_id, request.POST, request.user)
    watch_services.watch_issue(request.user, issue_id, Watch.SPONSORED)
    ActionLog.log_sponsor(offer)
    if issue.getSolutionsAcceptingPayments().count() > 0:
        messages.info(request, 'This issue is open for payments. You are free to choose: you can pay now, or you can wait until after the issue is finished. No pressure :-)')
    return redirect(offer.issue.get_view_link() + '?alert=SPONSOR')


def _actionbar(issue, myoffer, mysolution, user):
    bar = {}
    bar['sponsor'] = not user.is_authenticated or not myoffer or myoffer.status != Offer.OPEN
    bar['pay'] = myoffer and myoffer.status == Offer.OPEN
    bar['change'] = bar['pay']
    bar['revoke'] = bar['pay']
    bar['work'] = not user.is_authenticated or not mysolution or mysolution.status != Solution.IN_PROGRESS
    bar['resolve'] = mysolution and mysolution.status == Solution.IN_PROGRESS
    bar['abort'] = bar['resolve']
    return bar

def viewIssueLegacyTitle(request, issue_id):
    requested_title = title_key(issue_id)
    matches = [item for item in Issue.objects.all() if title_key(item.title) == requested_title]
    if len(matches) != 1:
        return HttpResponse(status=404, content='Issue not found')
    return redirect(matches[0].get_view_link(), permanent=True)


@never_cache
def viewIssue(request, issue_id):
    try:
        if str(issue_id).isdigit():
            issue = Issue.objects.get(pk=issue_id)
        else:
            issue = Issue.objects.filter(url_slug=issue_id).first()
            if issue is None:
                requested_title = title_key(issue_id)
                matches = [item for item in Issue.objects.all() if title_key(item.title) == requested_title]
                if len(matches) != 1:
                    logger.warning('Issue title URL did not resolve uniquely: %r (%s matches)', issue_id, len(matches))
                    return HttpResponse(status=404, content='Issue not found')
                issue = matches[0]
        if issue.redirectto_issue_id:
            return redirect(issue.redirectto_issue.get_view_link(), permanent=True)
        if timezone.now() - issue.updatedDate > timedelta(hours=1):
            issue.update_redundant_fields()
    except:
        return HttpResponse(status=404, content='Issue not found')

    if unquote(issue.get_view_link()) != request.path:
        return redirect(issue.get_view_link(), permanent=True)  # only allow one URL per issue
    if not str(issue_id).isdigit():
        return render(request, 'vue/index.html')
    #if issue.get_view_link_new() != request.path:
    #    return redirect(issue.get_view_link_new(), permanent=False)  # only allow one URL per issue

    #update issue language if there is no
    #language_services.update_language_if_empty(issue)

    myoffer = None
    mysolution = None
    show_alert = None

    if request.user.is_authenticated:
        myoffer = get_or_none(Offer, issue=issue, sponsor=request.user, status__in=[Offer.OPEN, Offer.REVOKED])
        mysolution = get_or_none(Solution, issue=issue,programmer=request.user)

    show_sponsor_popup = (request.GET.get('show_sponsor') == 'true')
    alert = request.GET.get('alert')
    if alert == 'KICKSTART':
        show_alert = 'issues/popup/popup_just_kickstarted.html'
    if alert == 'SPONSOR':
        show_alert = 'issues/popup/popup_just_sponsored.html'
    alert_reputation_revoking = mysolution and mysolution.status == Solution.IN_PROGRESS and mysolution.get_received_payments().count() > 0

    is_watching = request.user.is_authenticated and watch_services.is_watching_issue(request.user, issue.id)

    issue.if_voted_up = issue.if_voted_up_by_user(request.user)
    issue.if_voted_down = issue.if_voted_down_by_user(request.user)
    vote_ope = issue_services.get_ope_by_up_down_status(issue.if_voted_up, issue.if_voted_down)
    issue.vote_up_ope = vote_ope['vote_up_ope']
    issue.vote_down_ope = vote_ope['vote_down_ope']

    issue.solutionListWithVote = issue.getTechSolutionWithVote(request.user)
    for solution in issue.solutionListWithVote:
        vote_ope = issue_services.get_ope_by_up_down_status(solution.if_voted_up, solution.if_voted_down)
        solution.vote_up_ope = vote_ope['vote_up_ope']
        solution.vote_down_ope = vote_ope['vote_down_ope']

    crumbs = [HOME_CRUMB, {
        'link': issue.trackerURL,
        'name': 'issue: ' + issue.title,
        'blank': True,
    }]

    issue.issue_tags = tag_services.getIssueTagsForLanguage(issue_id, request.user.getUserLanguage())

    context = {
        'issue': issue,
        'is_watching': is_watching,
        'myoffer': myoffer,
        'mysolution': mysolution,
        'show_sponsor_popup': show_sponsor_popup,
        'show_alert': show_alert,
        'alert_reputation_revoking': alert_reputation_revoking,
        'crumbs': crumbs,
        'actionbar': _actionbar(issue, myoffer, mysolution, request.user)}

    return render(request, 'issues/issue.html', context)


def viewIssueNew(request, issue_id):
    try:
        issue = Issue.objects.get(pk=issue_id)
        if timezone.now() - issue.updatedDate > timedelta(hours=1):
            issue.update_redundant_fields()
    except:
        return HttpResponse(status=404, content='Issue not found')
    #if issue.get_view_link_new() != request.path:
    #    return redirect(issue.get_view_link_new(), permanent=True)  # only allow one URL per issue
    myoffer = None
    mysolution = None
    show_alert = None

    if(request.user.is_authenticated):
        myoffer = get_or_none(Offer, issue=issue, sponsor=request.user, status__in=[Offer.OPEN, Offer.REVOKED])
        mysolution = get_or_none(Solution, issue=issue,programmer=request.user)

    show_sponsor_popup = (request.GET.get('show_sponsor') == 'true')
    alert = request.GET.get('alert')
    if alert == 'KICKSTART':
        show_alert = 'issues/popup/popup_just_kickstarted.html'
    if alert == 'SPONSOR':
        show_alert = 'issues/popup/popup_just_sponsored.html'
    alert_reputation_revoking = mysolution and mysolution.status == Solution.IN_PROGRESS and mysolution.get_received_payments().count() > 0

    is_watching = request.user.is_authenticated and watch_services.is_watching_issue(request.user, issue.id)
    crumbs = [HOME_CRUMB, {
        'link': issue.trackerURL,
        'name': 'issue: ' + issue.title,
        'blank': True,
    }]

    context = {
        'issue': issue,
        'is_watching': is_watching,
        'myoffer': myoffer,
        'mysolution': mysolution,
        'show_sponsor_popup': show_sponsor_popup,
        'show_alert': show_alert,
        'alert_reputation_revoking': alert_reputation_revoking,
        'crumbs': crumbs,
        'actionbar': _actionbar(issue, myoffer, mysolution, request.user)}

    return render(request, 'issues/issue_new.html', context)


def vote(request):
    issue_id = request.POST.get('issue_id')
    vote_type = request.POST.get('vote_type')

    issue = Issue.objects.get(pk=issue_id)
    user = request.user

    if vote_type == 'up':
        issue_services.vote_issue_up(issue, request.user)
    elif vote_type == 'up_cancel':
        issue_services.vote_issue_up_cancel(issue, request.user)
    elif vote_type == 'up_from_down':
        issue_services.vote_issue_down_cancel(issue, request.user)
        issue_services.vote_issue_up(issue, request.user)
    elif vote_type == 'down':
        issue_services.vote_issue_down(issue, request.user)
    elif vote_type == 'down_cancel':
        issue_services.vote_issue_down_cancel(issue, request.user)
    elif vote_type == 'down_from_up':
        issue_services.vote_issue_up_cancel(issue, request.user)
        issue_services.vote_issue_down(issue, request.user)

    result = {
        'result': 'success'
    }

    return HttpResponse(json.dumps(result), content_type='application/json')


def voteSolution(request):
    solution_id = request.POST.get('solution_id')
    vote_type = request.POST.get('vote_type')
    logger.info(solution_id)
    solution = TechSolution.objects.get(pk=solution_id)

    if vote_type == 'up':
        issue_services.vote_solution_up(solution, request.user)
    elif vote_type == 'up_cancel':
        issue_services.vote_solution_up_cancel(solution, request.user)
    elif vote_type == 'up_from_down':
        issue_services.vote_solution_down_cancel(solution, request.user)
        issue_services.vote_solution_up(solution, request.user)
    elif vote_type == 'down':
        issue_services.vote_solution_down(solution, request.user)
    elif vote_type == 'down_cancel':
        issue_services.vote_solution_down_cancel(solution, request.user)
    elif vote_type == 'down_from_up':
        issue_services.vote_solution_up_cancel(solution, request.user)
        issue_services.vote_solution_down(solution, request.user)

    result = {
        'result': 'success'
    }

    return HttpResponse(json.dumps(result), content_type='application/json')


@login_required
def editIssueForm(request, issue_id):
    issue = get_object_or_404(Issue, pk=issue_id)
    if issue.createdByUser_id != request.user.id:
        return HttpResponse(status=403)
    if issue.mediawiki_page_id:
        return redirect(issue.mediawiki_edit_url)
    return render(request, 'vue/index.html')


@login_required
@only_post
def changeIssueVisibility(request):
    issue = get_object_or_404(Issue, pk=request.POST.get('issue_id'))
    if issue.createdByUser_id != request.user.id:
        return HttpResponse(status=403)
    visibility = request.POST.get('visibility')
    if visibility not in dict(Issue.VISIBILITY_CHOICES):
        return HttpResponse(status=400)
    issue.visibility = visibility
    issue.save(update_fields=['visibility'])
    return redirect(issue.get_view_link())


@login_required
@only_post
def editIssue(request):
    issue_id = int(request.POST['issue_id'])
    issue = Issue.objects.get(pk=issue_id)
    if issue.createdByUser_id != request.user.id:
        return HttpResponse(status=403)
    if issue.mediawiki_page_id:
        return redirect(issue.mediawiki_edit_url)
    logo = None
    if 'logo' in request.FILES and request.FILES['logo']:
        logo = request.FILES['logo']
    old_json = issue.to_json()
    issue = issue_services.change_existing_issue(issue_id, request.POST, logo, request.user)
    integration_failed = False
    try:
        from apps.issues.services.mediawiki_issues import create_issue_page
        create_issue_page(request, issue)
    except PageTitleCollision as collision:
        existing_issue = Issue.objects.filter(mediawiki_page_id=collision.page_id).first() if collision.page_id else None
        return render(request, 'issues/issue_collision.html', {
            'issue': issue,
            'existing_issue': existing_issue,
            'page_title': collision.title,
        }, status=409)
    except Exception as exc:
        from django.core.exceptions import ValidationError
        if isinstance(exc, ValidationError):
            messages.error(request, exc.messages[0])
            integration_failed = True
        else:
            raise
    ActionLog.log_edit_issue(issue=issue, user=request.user, old_json=old_json)
    if integration_failed:
        return redirect('issue_edit', issue.id)
    return redirect(issue.get_view_link())


@login_required
@only_post
def joinIssueAfterTitleCollision(request):
    issue = get_object_or_404(Issue, pk=request.POST.get('issue_id'))
    existing_issue = get_object_or_404(Issue, pk=request.POST.get('existing_issue_id'))
    if issue.createdByUser_id != request.user.id:
        return HttpResponse(status=403)
    content = f"{issue.title}\n\n{issue.description or ''}".strip()
    from apps.issues.services import comment_services
    comment_services.add_comment_to_issue(existing_issue.id, content, request.user)
    issue.redirectto_issue = existing_issue
    issue.status = 'redirected'
    issue.save(update_fields=['redirectto_issue', 'status'])
    return redirect(existing_issue.get_view_link())


@login_required
@only_post
def shareProjectAfterTitleCollision(request):
    issue = get_object_or_404(Issue, pk=request.POST.get('issue_id'))
    existing_issue = get_object_or_404(Issue, pk=request.POST.get('existing_issue_id'))
    if issue.createdByUser_id != request.user.id:
        return HttpResponse(status=403)
    new_title = request.POST.get('title', '').strip()
    if not new_title or title_key(new_title) == title_key(existing_issue.title):
        return render(request, 'issues/issue_collision.html', {
            'issue': issue, 'existing_issue': existing_issue,
            'page_title': existing_issue.title, 'title_error': True,
        }, status=400)
    issue.title = new_title
    if existing_issue.project is None:
        shared_project = Project.objects.filter(name=existing_issue.title).first()
        if shared_project is None:
            shared_project = Project.newProject(
                existing_issue.title, existing_issue.createdByUser or request.user,
                '', '', language=existing_issue.language or 'en', auto_created=True)
            shared_project.save()
        existing_issue.project = shared_project
        existing_issue.save(update_fields=['project'])
    issue.project = existing_issue.project
    if issue.project and issue.project.auto_created:
        issue.project.auto_created = False
        issue.project.save(update_fields=['auto_created'])
    issue.save(update_fields=['title', 'project'])
    try:
        from apps.issues.services.mediawiki_issues import create_issue_page
        create_issue_page(request, issue)
    except PageTitleCollision as collision:
        existing_issue = Issue.objects.filter(mediawiki_page_id=collision.page_id).first() if collision.page_id else None
        return render(request, 'issues/issue_collision.html', {
            'issue': issue, 'existing_issue': existing_issue,
            'page_title': collision.title,
        }, status=409)
    except Exception as exc:
        from django.core.exceptions import ValidationError
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else str(exc))
        return redirect('issue_edit', issue.id)
    return redirect(issue.get_view_link())


def saveProjectName(request):
    issue_id = int(request.POST['issue_id'])
    project_id = request.POST['project_id']
    project_name = request.POST['project_name']

    issue = Issue.objects.get(pk=issue_id)

    logger.info(issue.to_json())
    if project_id:
        project = Project.objects.get(pk=int(project_id))
        logger.info(project.__dict__)
        logger.info(project.id)
        project.name = project_name
        project.save()
    else:
        project = None
        found_projects = Project.objects.filter(name=project_name)
        if found_projects.count() >= 1:
            project = found_projects[0]
        else:
            project = Project.newProject(project_name, request.user, '', '')
            project.save()
        issue.project_id = project.id
        issue.save()

    return redirect(issue.get_view_link())

@login_required
def addIssueForm(request):
    trackerURL = request.GET.get('trackerURL', '')
    operation = request.GET.get('operation', '')
    if(trackerURL):
        issues = Issue.objects.filter(trackerURL__iexact=trackerURL)
        issue_already_exists = issues.count() >= 1
        if(issues.count() > 1):
            logger.warning("Database inconsistency: more than one issue found with url = %s"%trackerURL)
        if(issue_already_exists):
            return redirect(issues[0].get_view_link()+'?show_sponsor=true&c=s')

    #avalible languages
    available_languages = Languages.available_languages();

    return render(request, 'issues/add_issue.html',
        {
            'trackerURL': trackerURL,
            'operation': operation,
            'available_languages': available_languages,
         })


def _currency_options(offer):
    is_brazilian = offer.sponsor.getUserInfo().brazilianPaypal
    btc = {'currency': 'BTC',
           'selectLabel': 'Bitcoin',
           'rate': currency_service.get_rate(offer.currency, 'BTC')}
    if is_brazilian:
        brl = {'currency': 'BRL',
               'selectLabel': 'R$, usando Paypal',
               'rate': currency_service.get_rate(offer.currency, 'BRL')}
        return [brl, btc]
    else:
        usd = {'currency': 'USD',
               'selectLabel': 'US$, using Paypal',
               'rate': currency_service.get_rate(offer.currency, 'USD')}
        return [usd, btc]


@login_required
def payOfferForm(request, offer_id):
    offer = Offer.objects.get(pk=offer_id)
    is_brazilian = offer.sponsor.getUserInfo().brazilianPaypal

    solutions_accepting_payments = offer.issue.getSolutionsAcceptingPayments()
    if not solutions_accepting_payments:
        messages.error(request, 'No developers are accepting payments for this issue yet')
        return redirect(offer.issue.get_view_link())

    solutions_dict = []
    for solution in solutions_accepting_payments:
        programmer_userinfo = solution.programmer.getUserInfo()
        try:
            accepts_paypal = paypal_services.accepts_paypal_payments(solution.programmer)
        except BaseException as e:
            traceback.print_exc()
            messages.error(request, 'Error communicating with Paypal: %s' % e)
            mail_services.notify_admin('Error determining if user accepts paypal', traceback.format_exc())
            return redirect(offer.issue.get_view_link())
        solutions_dict.append({
            'id': solution.id,
            'status': solution.status,
            'programmerUsername': solution.programmer.username,
            'acceptsPaypal': accepts_paypal,
            'acceptsBitcoin': True and programmer_userinfo.bitcoin_receive_address,
            'imglink': solution.programmer.gravatar_url_small()
        })
    currency_options = _currency_options(offer)
    return render(request, 'issues/pay_offer_angular.html',
                              {
                                  'offer': offer,
                                  'count': len(solutions_dict),
                                  'currency_options': currency_options,
                                  'currency_options_json': json.dumps(currency_options),
                                  'is_brazilian': is_brazilian,
                                  'solutions_json': json.dumps(solutions_dict)
                              })

@login_required
@only_post
def payOffer(request):
    # print '22333'
    # offer = Offer.objects.get(pk=4)
    # payment = Payment.objects.get(pk=7)
    # return paypal_views.payOffer(request, offer, payment)

    offer_id = int(request.POST['offer_id'])
    offer = Offer.objects.get(pk=offer_id)
    if offer.status == Offer.PAID:
        raise BaseException('offer %s is already paid' % offer.id + '. User %s' % request.user)
    if offer.sponsor.id != request.user.id:
        raise BaseException('offer %s cannot be paid by user %s' % (offer.id, request.user.id))
    payment = _generate_payment_entity(offer, request.POST)
    if payment.currency == 'USD' or payment.currency == 'BRL':
        return paypal_views.payOffer(request, offer, payment)
    elif payment.currency == 'BTC':
        return bitcoin_views.payOffer(request, offer, payment)
    else:
        raise BaseException('Unknown currency: %s' % payment.currency)


def _generate_payment_entity(offer, dict):
    count = int(dict['count'])
    currency = dict['currency']
    payment = Payment.newPayment(offer, currency)
    parts = []
    sum = Decimal(0)
    btc_fee = Decimal(0)
    for i in range(count):
        pay_str = dict.get('pay_%s' % i)
        solution_id = int(dict['solutionId_%s' % i])
        if pay_str:
            pay = Decimal(pay_str)
            if pay > 0:
                solution = Solution.objects.get(pk=solution_id)
                part = PaymentPart.newPart(payment, solution, pay)
                parts.append(part)
                sum += pay
                if currency == 'BTC':
                    btc_fee += settings.BITCOIN_FEE
    payment.fee = sum * settings.FS_FEE
    payment.total = sum
    payment.bitcoin_fee = btc_fee
    convert_twoplaces = currency == 'USD' or currency == 'BRL'
    if convert_twoplaces:
        payment.fee = twoplaces(payment.fee)
        payment.total = twoplaces(payment.total)
    payment.save()
    for part in parts:
        part.payment = payment
        if convert_twoplaces:
            part.price = twoplaces(part.price)
        part.save()
    return payment

