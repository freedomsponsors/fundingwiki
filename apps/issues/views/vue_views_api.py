# Create your views here.
from django.core.serializers import serialize
from django.http import JsonResponse
from django.http.response import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view
from rest_framework.views import APIView
from apps.issues.models import Issue as IssueModel
from apps.issues.serializers import IssuesSerializer
from rest_framework.response import Response
from apps.issues.models import *
from django.db.models import Q, Count
from django.core.exceptions import ObjectDoesNotExist
from apps.mediawiki_auth.decorators import requires_identity


from apps.issues.services import faiss_services, issue_discovery_services, redis_services, openai_services, user_services, wikidata_services, issue_services


class Issues(APIView):
    def get(self, request):
        issues = IssueModel.objects.order_by('-creationDate')

        # search by keyword
        search = request.GET.get('search', '')
        if search:
            issues = issues.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )
        
        issues = issues.annotate(solution_count=Count('techsolution'))

        serializer = IssuesSerializer(issues, many=True)

        return Response(serializer.data)

    def post(self, request):
        content = request.data.get('issue_content')
        id = request.data.get('id')

        try:
            if id :
                issue = IssueModel.objects.get(id=id)

                content = content.strip()
                title_end = min(
                    (content.find('。') if content.find('。') != -1 else float('inf')),
                    (content.find('.') if content.find('.') != -1 else float('inf')),
                    (content.find('\n') if content.find('\n') != -1 else float('inf'))
                )
                if title_end != float('inf'):
                    issue.title = content[:title_end].strip()
                    content = content[title_end:].strip()
                else:
                    issue.title = content.strip()

                issue.description = content
            else:
                issue = IssueModel.newIssueSimple(content=content)
        except ObjectDoesNotExist:
            return Response({"code": 400, "msg": "record not exist:"+id}, status=400)

        mw_user = getattr(request, 'mw_user', None)
        if mw_user:
            issue.createdByUser = request.user
            issue.issue_from = 'guest'
        else:
            issue.createdByUser = user_services.getAnonymousUser()
            issue.issue_from = 'anonymous'

        issue.faiss_id = faiss_services.add_to_faiss(issue.description)
        issue.save()

        # save tags
        tags = request.data.get('tags', [])
        if tags:
            MultilingualTag.saveTags(tags, issue, bool(id))

        # update user embedding
        # TODO: Implement update_user_embedding for MWUser if need it
        # if mw_user:
        #     faiss_services.update_user_embedding(mw_user)

        # if not authenticated, map to cookie id
        if not mw_user:
            user_identify = request.COOKIES.get('user_identify')
            if user_identify:
                redis_key = 'site_ideas_' + user_identify
                redis_services.add_to_list(redis_key, issue.id)
                print(redis_services.get_list(redis_key))

        # Related issues can be generated here when that feature is enabled.

        result = {
            'result': 'ok'
        }
        return JsonResponse(result)

    def delete(self, request):
        id = request.GET.get('id')
        item = get_object_or_404(IssueModel, pk=id)
        item.delete()

        # update user embedding
        if request.user.is_authenticated:
            faiss_services.update_user_embedding(request.user)

        result = {
            'result': 'ok'
        }
        return JsonResponse(result)

class IssuesImport(APIView):
    def post(self, request):

        return Response({})


class IssuesMine(APIView):
    def get(self, request):
        if request.user.is_authenticated:
            issues = IssueModel.objects.filter(createdByUser=request.user).order_by('-creationDate').all()
        else:
            issues = IssueModel.objects.none()
            user_identify = request.COOKIES.get('user_identify')
            if user_identify:
                redis_key = 'site_ideas_' + user_identify
                idea_ids = redis_services.get_list(redis_key)
                issues = IssueModel.objects.filter(id__in=idea_ids).order_by('-creationDate').all()

        issues = issues.annotate(solution_count=Count('techsolution'))

        serializer = IssuesSerializer(issues, many=True)

        # Add the caller's vote state to every issue.
        for item in serializer.data:
            _add_vote_info_to_issue(request, item, issues)

        return Response(serializer.data)


class IssuesInterested(APIView):
    def get(self, request):
        issue_list = []
        if request.user.is_authenticated:
            issue_list = issue_discovery_services.get_user_suggested_issues(request.user, number=5)
        else:
            user_identify = request.COOKIES.get('user_identify')
            issue_list = issue_discovery_services.get_user_cookie_suggested_issues(user_identify, number=5)

        if hasattr(issue_list, 'annotate'):
            issue_list = issue_list.annotate(solution_count=Count('techsolution'))

        serializer = IssuesSerializer(issue_list, many=True)

        # Add the caller's vote state to every issue.
        for item in serializer.data:
            _add_vote_info_to_issue(request, item, issue_list)

        return Response(serializer.data)


class IssuesSimilar(APIView):
    def get(self, request):
        id = request.GET.get('id')
        print(id)
        issue = IssueModel.objects.get(id=id)
        issues = issue_discovery_services.get_suggested_issues_by_issue(issue, 3)
        issues = issues.annotate(solution_count=Count('techsolution'))
        serializer = IssuesSerializer(issues, many=True)

        return Response(serializer.data)


class User(APIView):
    def get(self, request):
        result = {
            'logged_in':0,
            'username':''
        }
        if request.user.is_authenticated:
            result['logged_in'] = 1
            result['username'] = request.user.username

        return Response(result)


@api_view(['POST'])
@requires_identity(level='guest', api_only=True)
def issue_vote(request):
    issue_id = request.data.get('id')
    vote_type = request.data.get('vote_type')

    issue = IssueModel.objects.get(pk=issue_id)

    user = request.user if request.user.is_authenticated else user_services.getAnonymousUser()

    if vote_type == 'up':
        issue_services.vote_issue_up(issue, user)
    elif vote_type == 'up_cancel':
        issue_services.vote_issue_up_cancel(issue, user)
    elif vote_type == 'up_from_down':
        issue_services.vote_issue_down_cancel(issue, user)
        issue_services.vote_issue_up(issue, user)
    elif vote_type == 'down':
        issue_services.vote_issue_down(issue, user)
    elif vote_type == 'down_cancel':
        issue_services.vote_issue_down_cancel(issue, user)
    elif vote_type == 'down_from_up':
        issue_services.vote_issue_up_cancel(issue, user)
        issue_services.vote_issue_down(issue, user)

    result = {
        'result': 'success'
    }

    return Response(result)


@api_view(['GET'])
def get_issue_by_id(request):
    id = request.query_params.get('id')
    issue = IssueModel.objects.filter(id=id).annotate(solution_count=Count('techsolution')).first()
    
    serializer = IssuesSerializer(issue)
    serializer_data = serializer.data.copy()

    _add_vote_info_to_issue(request, serializer_data, [issue])

    serializer_data['count_solution'] = issue.techsolution_set.count()

    return Response(serializer_data)


def _add_vote_info_to_issue(request, data, issue_list):
    if request.user.is_authenticated:
        check_vote_user = request.user
    else:
        check_vote_user = user_services.getAnonymousUser()

    voted_issue_up_ids = issue_discovery_services.get_issue_ids_voted_up_by_user(check_vote_user, issue_list=issue_list)
    voted_issue_down_ids = issue_discovery_services.get_issue_ids_voted_down_by_user(check_vote_user, issue_list=issue_list)

    data['is_voted_up'] = data['id'] in voted_issue_up_ids
    data['is_voted_down'] = data['id'] in voted_issue_down_ids

    vote_ope = issue_discovery_services.get_ope_by_up_down_status(data['is_voted_up'], data['is_voted_down'])
    data['vote_up_ope'] = vote_ope['vote_up_ope']
    data['vote_down_ope'] = vote_ope['vote_down_ope']


@api_view(['GET'])
def get_languages(request):
    available_languages = Languages.available_languages();
    return Response(list(available_languages))


@api_view(['POST'])
def suggest_tags(request):
    search = request.data.get('search')
    language = request.data.get('language')
    if not language:
        language = request.user.getUserLanguage()

    result = wikidata_services.searchConcept(search, language, 3)
    print('suggest_tags result:', result)
    return Response(result)





