from django.urls import path, re_path
from apps.issues.views import user_views
from apps.issues.views import vue_views_api
from apps.issues.views.vue_views_api import *
from apps.issues.views.vue_tech_solution import TechSolution, TechSolutionComment

urlpatterns = [
    path('issues', Issues.as_view()),
    path('issues_import', IssuesImport.as_view()),
    path('issues_interested', IssuesInterested.as_view()),
    path('issues_my', IssuesMine.as_view()),
    path('issues_similar', IssuesSimilar.as_view()),
    path('user', User.as_view()),
    path('issue_vote', vue_views_api.issue_vote),
    path('get_issue_by_id', vue_views_api.get_issue_by_id),
    path('get_languages', vue_views_api.get_languages),
    path('suggest_tags', vue_views_api.suggest_tags),
    path('tech_solution', TechSolution.as_view()),
    path('tech_solution_comment', TechSolutionComment.as_view()),
]
