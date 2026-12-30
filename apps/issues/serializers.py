from rest_framework import serializers
from apps.issues.models import *
from django.conf import settings
from apps.issues.utils.djangology_utils import djangology_url_special_chars


# This file contains serializers used by Djangology project
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']


class ProjectSerializer(serializers.ModelSerializer):
    issues_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = (
            'id',
            'name',
            'issues_count',
            'description',
            'homeURL',
            'trackerURL',
            'image3x1',
        )

    def get_issues_count(self, obj):
        issues_count = getattr(obj, 'issues_count', None)
        return issues_count if issues_count is not None else obj.issues.count()


class MediaSerializer(serializers.ModelSerializer):

    class Meta:
        model = Media
        fields = ('id', 'title', 'content', 'url', 'createdByUser', 'karma', 'type', 'issue', 'creationDate', 'updatedDate', 'deleted', 'image')
        read_only_fields = ('id', 'createdByUser', 'karma', 'creationDate', 'issue', 'deleted', 'type', 'updatedDate', 'url', 'image')

    def create(self, validated_data):
        return Media.objects.create(**validated_data)


class TechSolutionCommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    if_mine = serializers.SerializerMethodField()

    class Meta:
        model = TechSolutionComment
        fields = ('id', 'author', 'creationDate', 'content', 'if_mine')
        read_only_fields = ('id', 'author', 'creationDate')

    def get_if_mine(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.author_id == request.user.id)


class TechSolutionsSerializer(serializers.ModelSerializer):
    createdByUser = UserSerializer(read_only=True, allow_null=True)
    techsolutioncomment_set = TechSolutionCommentSerializer(many=True, read_only=True)
    if_mine = serializers.SerializerMethodField()

    class Meta:
        model = TechSolution
        fields = ('id', 'title', 'content', 'createdByUser', 'karma', 'issue', 'creationDate', 'updatedDate', 'deleted', 'techsolutioncomment_set', 'if_mine')
        read_only_fields = ('id', 'createdByUser', 'karma', 'creationDate', 'issue', 'deleted')

    def validate_title(self, value):
        if djangology_url_special_chars(value):
            raise serializers.ValidationError("Name characters not allowed")
        return value

    # Create an object without save it on db
    def generate(self):
        return TechSolution(**self.validated_data)

    def get_if_mine(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.createdByUser_id == request.user.id)


class TechSolutionsHistEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = TechSolutionHistEvent
        fields = ('id', 'eventDate', 'json', 'event', 'techSolution')


class IssueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Issue
        fields = ('id', 'title', 'description', 'creationDate', 'updatedDate', 'createdByUser')
        read_only_fields = ('id', 'createdByUser', 'creationDate')
    # Create an object without save it on db
    def create(self):
        return Issue(**self.validated_data)


class IssuesSerializer(serializers.ModelSerializer):
    solution_count = serializers.SerializerMethodField()
    point = serializers.IntegerField(source='points', read_only=True)
    createdByUser = UserSerializer(read_only=True, allow_null=True)
    projects = ProjectSerializer(many=True, read_only=True)
    tags = serializers.SerializerMethodField()
    issue_link = serializers.SerializerMethodField()
    edit_link = serializers.SerializerMethodField()

    class Meta:
        model = Issue
        fields = '__all__'

    def get_field_names(self, declared_fields, info):
        fields = super().get_field_names(declared_fields, info)
        return fields + [name for name in declared_fields if name not in fields]

    def get_issue_link(self, obj):
        return obj.get_view_link()

    def get_edit_link(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated or obj.createdByUser_id != request.user.id:
            return None
        if obj.mediawiki_page_id:
            return obj.mediawiki_edit_url
        from django.urls import reverse
        return reverse('issue_edit', kwargs={'issue_id': obj.id})

    def get_solution_count(self, obj):
        if hasattr(obj, 'solution_count'):
            return obj.solution_count

        solutions = getattr(obj, 'techsolution_set', None)
        return solutions.count() if solutions is not None else 0

    def get_tags(self, obj):
        tag_issue_list = MultilingualTagIssue.objects.filter(issue=obj).order_by('id')
        return [
            {
                'qid': 'q' + str(item.qid),
                'title': item.title,
                'description': item.description,
            }
            for item in tag_issue_list
        ]
