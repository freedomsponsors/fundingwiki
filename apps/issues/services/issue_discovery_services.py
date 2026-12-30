import os

import numpy as np
import faiss
from django.db.models import When, Case
from openai import OpenAI, embeddings
import redis
import hashlib, time, random
import json

from apps.issues.models import Issue, UserIssueVote
from apps.issues.services import faiss_services, redis_services, openai_services, user_services, issue_services


# get suggest ideas for user
def get_user_suggested_issues(user, number=10):
    user_embedding = faiss_services.get_user_embedding(user)

    indexes = faiss_services.query_faiss(user_embedding)
    ideas_list = get_issues_by_faiss_ids(indexes, number, issues_not_from_user=user)

    return ideas_list


# get suggest ideas for user cookie
def get_user_cookie_suggested_issues(user_identify, number=10):
    if not user_identify:
        return []

    # get content list
    redis_key = 'site_ideas_' + user_identify
    idea_ids = redis_services.get_list(redis_key)
    if not idea_ids:
        return []
    ideas_content_list = Issue.objects.filter(id__in=idea_ids).order_by('-creationDate').values_list('description', flat=True)

    # get embedding
    embedding = faiss_services.get_embedding_from_text_list(ideas_content_list)

    # query faiss
    indexes = faiss_services.query_faiss(embedding)

    # get ideas
    ideas_list = get_issues_by_faiss_ids(indexes, number, id_not_in=idea_ids)

    return ideas_list


# get suggest ideas for one specific idea
def get_suggested_issues_by_issue(issue, number=10):
    embedding = faiss_services.get_embedding(issue.description)
    indexes = faiss_services.query_faiss(embedding)

    ideas_list = get_issues_by_faiss_ids(indexes, number, id_not_in=[issue.id])

    return ideas_list


#get ideas by faiss ids
def get_issues_by_faiss_ids(faiss_ids, number=10, id_not_in=None, issues_not_from_user=False):
    if faiss_ids is None or len(faiss_ids) == 0:
        return Issue.objects.none()
    issues = Issue.objects.filter(faiss_id__in=faiss_ids)

    if id_not_in:
        issues = issues.exclude(id__in=id_not_in)

    if issues_not_from_user:
        issues = issues.exclude(createdByUser=issues_not_from_user)

    # make the results in order of faiss_ids
    preserved = Case(*[When(faiss_id=pk, then=pos) for pos, pk in enumerate(faiss_ids)])
    issues = issues.order_by('-points', preserved)[:number]

    return issues


# generate one related ideas from one idea
def generate_one_related_issue(issue_original):
    content = openai_services.generate_related_issue(issue_original.description)
    if not content:
        return

    # save idea
    issue = Issue.newIssueSimple(content, createdByUser=user_services.getOpenaiUser())
    issue.issue_from = 'openai:' + str(issue_original.id)
    issue.faiss_id = faiss_services.add_to_faiss(issue.description)
    issue.createdByUser = user_services.getOpenaiUser()
    issue.save()


# idea vote
def vote_issue_up(issue, user):
    issue_services.vote_issue_up(issue, user)


def vote_issue_up_cancel(issue, user):
    issue_services.vote_issue_up_cancel(issue, user)


def vote_issue_down(issue, user):
    issue_services.vote_issue_down(issue, user)


def vote_issue_down_cancel(issue, user):
    issue_services.vote_issue_down_cancel(issue, user)


def get_issue_ids_voted_up_by_user(user, issue_list=None):
    votes = UserIssueVote.objects.filter(user=user, voteType='UP')

    if issue_list:
        issue_ids = [item.id for item in issue_list]
        votes = votes.filter(issue__in=issue_ids)

    return votes.values_list('issue', flat=True)


def get_issue_ids_voted_down_by_user(user, issue_list=None):
    votes = UserIssueVote.objects.filter(user=user, voteType='DOWN')

    if issue_list:
        issue_ids = [item.id for item in issue_list]
        votes = votes.filter(issue__in=issue_ids)

    return votes.values_list('issue', flat=True)


def get_ope_by_up_down_status(if_voted_up, if_voted_down):
    vote_ope = {}
    if if_voted_up:
        vote_ope['vote_up_ope'] = 'up_cancel'
        vote_ope['vote_down_ope'] = 'down_from_up'
    else:
        if if_voted_down:
            vote_ope['vote_up_ope'] = 'up_from_down'
            vote_ope['vote_down_ope'] = 'down_cancel'
        else:
            vote_ope['vote_up_ope'] = 'up'
            vote_ope['vote_down_ope'] = 'down'
    return vote_ope
