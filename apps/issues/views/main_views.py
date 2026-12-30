# Create your views here.

from django.http import HttpResponseRedirect
from django.contrib.auth import logout as auth_logout
from django.http.response import HttpResponse
from django.template import  RequestContext
from django.shortcuts import render, redirect, resolve_url
from apps.issues.services import issue_services
from apps.issues.services.mail_services import *
from apps.issues.services import stats_services
from django.contrib import messages
import logging
from apps.issues.services import testmail_service
# from apps.issues.views import HOME_CRUMB
from django.contrib.auth import authenticate, login as auth_login


logger = logging.getLogger(__name__)


def redirect_core(request):
    return redirect(request.get_full_path().split('/core')[1])


def logout(request):
    """Logs out user"""
    auth_logout(request)
    return HttpResponseRedirect('/')


def login(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user)  # Logs the user in
            print('user logged in')
        if request.user.is_authenticated:
            print('user authenticated')
            if 'next' in request.GET:
                return redirect(request.GET['next'])
            else:
                return redirect('/')

    return render(request, 'registration/login.html',
        {})


def admail(request):
    if request.user.is_superuser:
        mail_to = request.POST.get('mail_to')
        if mail_to:
            subject = request.POST.get('subject', '')
            body = request.POST.get('body', '')
            if mail_to == 'some':
                emails = request.POST.get('emails', '').split(',')
                count = 0
                for email in emails:
                    plain_send_mail(email.strip(), subject, body, settings.ADMAIL_FROM_EMAIL)
                    count += 1
            elif mail_to == 'all':
                count = send_mail_to_all_users(subject, body, settings.ADMAIL_FROM_EMAIL)
            messages.info(request, 'mail sent to %s users' % count)
    else:
        messages.info(request, 'nice try :-). If you do find a hole, please have the finesse to let us know though.')
    return render(request, 'issues/admail.html', {})


def rates(request):
    data = {
        'usd2usd': currency_service.get_rate('USD', 'USD'),
        'usd2brl': currency_service.get_rate('USD', 'BRL'),
        'usd2btc': currency_service.get_rate('USD', 'BTC'),
        'btc2usd': currency_service.get_rate('BTC', 'USD'),
        'btc2btc': currency_service.get_rate('BTC', 'BTC'),
        'btc2brl': currency_service.get_rate('BTC', 'BRL'),
    }
    return HttpResponse(json.dumps(data, indent=4), content_type="application/json")


def mailtest(request):
    to = ''
    if request.user.is_superuser:
        to = request.POST.get('to')
        test = request.POST.get('test')
        if test:
            testmail_service.mailtest(test, to)
            msg = 'test mail %s sent to %s.' % (test, to)
            messages.info(request, msg)
    else:
        messages.info(request, 'nice try :-). If you do find a hole, please have the finesse to let us know though.')
    return render(request, 'issues/mailtest.html', {'to': to})


def home(request):
    if request.COOKIES.get('oldpage') == '0':
        return redirect('/')
    issues_sponsoring = issue_services.search_issues(is_sponsored=True)[0:3]
    issues_kickstarting = issue_services.search_issues(is_sponsored=False)[0:3]
    crumbs = [HOME_CRUMB]
    issues_sponsoring = json.dumps(issue_services.to_card_dict(issues_sponsoring))
    issues_kickstarting = json.dumps(issue_services.to_card_dict(issues_kickstarting))
    return render(request, 'issues/home.html',
        {'issues_sponsoring': issues_sponsoring,
         'issues_kickstarting': issues_kickstarting,
         'crumbs': crumbs}
    )


def newhome(request):
    if request.COOKIES.get('oldpage') == '1':
        return redirect('/oldhome')
    issues_sponsoring = issue_services.search_issues(is_sponsored=True)[0:3]
    issues_kickstarting = issue_services.search_issues(is_sponsored=False)[0:3]
    crumbs = [HOME_CRUMB]
    issues_sponsoring = json.dumps(issue_services.to_card_dict(issues_sponsoring))
    issues_kickstarting = json.dumps(issue_services.to_card_dict(issues_kickstarting))
    return render(request, 'issues/newhome.html',
        {'issues_sponsoring': issues_sponsoring,
         'issues_kickstarting': issues_kickstarting,
         'crumbs': crumbs}
    )


def homestartIssue(request):
    post_data = request.POST.copy()
    post_data['title'] = post_data['issue_text'].splitlines()[0]
    post_data['description'] = post_data['issue_text']
    #logger.info(post_data)
    issue = issue_services.kickstart_new_issue(post_data, request.user)
    return redirect(issue.get_view_link() + '?alert=KICKSTART')


def randomIssue(request):
    issue = issue_services.randomIssue()
    logger.info(issue.get_view_link())
    # logger.info(request.COOKIES.get('sessionid'))
    return redirect(issue.get_view_link())


def switchOldPage(request):
    oldpage = 0
    if request.POST.get('to') == 'old':
        oldpage = 1

    dict = {
        'result':'ok'
    }
    res = HttpResponse(json.dumps(dict), content_type='application/json')
    res.set_cookie('oldpage', oldpage)
    return res


def login_error(request):
    return redirect('/')


def sitemap(request):
    issues = Issue.objects.all()
    projects = Project.objects.filter(auto_created=False)
    user_infos = UserInfo.objects.select_related('user').all()
    return render(request, 'issues/sitemap.xml',
                              {'issues': issues,
                               'projects': projects,
                               'user_infos': user_infos},
                              mimetype='text/xml')


def stats(request):
    stats = stats_services.get_stats()
    resolve_url('feedback')
    return render(request, 'issues/stats.html',
        {'stats': stats})

def _throwIfNotObjAuthor(objAuthorId, user, string):
    if not objAuthorId == user.id:
        raise BaseException('Security error. ' + str(user.id) + ' is not author (' + string + ') author. (Hey, if you do hack us, have the finesse to let us know, please - we are all firends here, right? ;-)')

