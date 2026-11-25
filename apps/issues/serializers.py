from rest_framework import serializers
from apps.issues.models import *
from django.conf import settings
from apps.issues.utils.djangology_utils import djangology_url_special_chars
from apps.issues.services import user_services


# This file contains serializers used by Djangology project
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']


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
            if request is None:
                return False
    
            if not hasattr(self, "_anon_user_cache"):
                if request.user.is_authenticated:
                    self._anon_user_cache = None
                else:
                    self._anon_user_cache = user_services.getAnonymousUser()
    
            if request.user.is_authenticated:
                return obj.author_id == request.user.id
            else:
                anon_user = self._anon_user_cache
                return obj.author_id == anon_user.id


class TechSolutionsSerializer(serializers.ModelSerializer):
    createdByUser = UserSerializer(read_only=True)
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
        if request is None:
            return False

        if not hasattr(self, "_anon_user_cache"):
            if request.user.is_authenticated:
                self._anon_user_cache = None
            else:
                self._anon_user_cache = user_services.getAnonymousUser()

        if request.user.is_authenticated:
            return obj.createdByUser_id == request.user.id
        else:
            anon_user = self._anon_user_cache
            return obj.createdByUser_id == anon_user.id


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
    createdByUser = UserSerializer()
    tags = serializers.SerializerMethodField()

    class Meta:
        model = Issue
        fields = '__all__'

    def get_field_names(self, declared_fields, info):
        fields = super().get_field_names(declared_fields, info)
        return fields + [name for name in declared_fields if name not in fields]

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
