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
from django.db.models import Q, Count, Prefetch
from django.core.exceptions import ObjectDoesNotExist
from apps.mediawiki_auth.decorators import requires_identity


from apps.issues.services import faiss_services, issue_discovery_services, redis_services, openai_services, wikidata_services, issue_services


class Issues(APIView):
    def get(self, request):
        issues = (
            IssueModel.objects
            .select_related('createdByUser')
            .prefetch_related(Prefetch(
                'projects',
                queryset=Project.objects.annotate(issues_count=Count('issues')),
            ))
            .order_by('-creationDate')
        )

        # search by keyword
        search = request.GET.get('search', '')
        if search:
            issues = issues.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )
        
        issues = issues.annotate(solution_count=Count('techsolution'))

        serializer = IssuesSerializer(issues, many=True, context={'request': request})
        issue_data = serializer.data
        _add_vote_info_to_issues(request, issue_data)

        return Response(issue_data)

    @method_decorator(requires_identity(level='guest', api_only=True))
    def post(self, request):
        content = request.data.get('issue_content')
        id = request.data.get('id')

        if id:
            try:
                issue = IssueModel.objects.get(id=id)
            except ObjectDoesNotExist:
                return Response({"code": 404, "msg": "Issue not found"}, status=404)
            if issue.createdByUser_id != request.user.id:
                return Response({"code": 403, "msg": "You cannot edit this Issue"}, status=403)
            if issue.mediawiki_page_id:
                return Response({"result": "mediawiki", "edit_url": issue.mediawiki_edit_url}, status=409)

            title = (request.data.get('title') or issue.title).strip()
            description = (content or '').strip()
            visibility = request.data.get('visibility', issue.visibility)
            if visibility not in dict(IssueModel.VISIBILITY_CHOICES):
                visibility = issue.visibility
            old_json = issue.to_json()
            issue = issue_services.change_existing_issue(
                issue.id, {'title': title, 'description': description, 'visibility': visibility},
                None, request.user,
            )
            try:
                from apps.issues.services.mediawiki_issues import PageTitleCollision, create_issue_page
                create_issue_page(request, issue)
            except PageTitleCollision as collision:
                return Response({
                    'result': 'title_collision', 'page_id': collision.page_id,
                    'title': collision.title,
                }, status=409)
            except Exception as exc:
                from django.core.exceptions import ValidationError
                if isinstance(exc, ValidationError):
                    return Response({'result': 'sync_error', 'message': str(exc)}, status=400)
                raise
            ActionLog.log_edit_issue(issue=issue, user=request.user, old_json=old_json)
            issue.faiss_id = faiss_services.add_to_faiss(issue.description)
            issue.save(update_fields=['faiss_id'])
            tags = request.data.get('tags', [])
            if tags:
                MultilingualTag.saveTags(tags, issue, True)
            return Response({
                'result': 'ok', 'redirect_url': issue.get_view_link(),
                'issue_link': issue.get_view_link(),
                'edit_url': issue.mediawiki_edit_url,
            })

        content = (content or '').strip()
        issue = IssueModel.newIssueSimple(content=content, createdByUser=request.user)
        issue.createdByUser = request.user
        issue.issue_from = 'guest'
        issue.faiss_id = faiss_services.add_to_faiss(issue.description)
        issue.save()

        if issue.project_id:
            issue.projects.add(issue.project)

        # Save tags for a newly created Issue.
        tags = request.data.get('tags', [])
        if tags:
            MultilingualTag.saveTags(tags, issue, False)

        # update user embedding
        # TODO: Implement update_user_embedding for MWUser if need it
        # if mw_user:
        #     faiss_services.update_user_embedding(mw_user)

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

        serializer = IssuesSerializer(issues, many=True, context={'request': request})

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

        serializer = IssuesSerializer(issue_list, many=True, context={'request': request})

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
        serializer = IssuesSerializer(issues, many=True, context={'request': request})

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

    user = request.user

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
    slug = request.query_params.get('slug')
    if slug:
        issue_query = IssueModel.objects.filter(url_slug=slug)
    else:
        issue_query = IssueModel.objects.filter(id=request.query_params.get('id'))
    issue = issue_query.annotate(solution_count=Count('techsolution')).first()
    if issue is None:
        return Response({'detail': 'Issue not found'}, status=404)

    serializer = IssuesSerializer(issue, context={'request': request})
    serializer_data = serializer.data.copy()

    _add_vote_info_to_issue(request, serializer_data, [issue])

    serializer_data['count_solution'] = issue.techsolution_set.count()

    return Response(serializer_data)


def _add_vote_info_to_issue(request, data, issue_list):
    if request.user.is_authenticated:
        check_vote_user = request.user
        voted_issue_up_ids = issue_discovery_services.get_issue_ids_voted_up_by_user(check_vote_user, issue_list=issue_list)
        voted_issue_down_ids = issue_discovery_services.get_issue_ids_voted_down_by_user(check_vote_user, issue_list=issue_list)
    else:
        voted_issue_up_ids = ()
        voted_issue_down_ids = ()

    data['is_voted_up'] = data['id'] in voted_issue_up_ids
    data['is_voted_down'] = data['id'] in voted_issue_down_ids

    vote_ope = issue_discovery_services.get_ope_by_up_down_status(data['is_voted_up'], data['is_voted_down'])
    data['vote_up_ope'] = vote_ope['vote_up_ope']
    data['vote_down_ope'] = vote_ope['vote_down_ope']


def _add_vote_info_to_issues(request, data):
    issue_ids = [item['id'] for item in data]
    if request.user.is_authenticated:
        voted_issue_up_ids = set(UserIssueVote.objects.filter(
            user=request.user, voteType='UP', issue_id__in=issue_ids,
        ).values_list('issue_id', flat=True))
        voted_issue_down_ids = set(UserIssueVote.objects.filter(
            user=request.user, voteType='DOWN', issue_id__in=issue_ids,
        ).values_list('issue_id', flat=True))
    else:
        voted_issue_up_ids = set()
        voted_issue_down_ids = set()

    for item in data:
        item['is_voted_up'] = item['id'] in voted_issue_up_ids
        item['is_voted_down'] = item['id'] in voted_issue_down_ids
        vote_ope = issue_discovery_services.get_ope_by_up_down_status(
            item['is_voted_up'], item['is_voted_down'],
        )
        item['vote_up_ope'] = vote_ope['vote_up_ope']
        item['vote_down_ope'] = vote_ope['vote_down_ope']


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





