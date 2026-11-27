from rest_framework import serializers
from .models import Task


class SubtaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = [
            "id",
            "parent",
            "title",
            "description",
            "due_date",
            "priority",
            "completed",
            "recurrence",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "parent", "created_at", "updated_at"]

    def validate_title(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("must not be empty")
        return value.strip()

    def validate_description(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("must not be empty")
        return value.strip()


class TaskSerializer(serializers.ModelSerializer):
    subtasks = SubtaskSerializer(many=True, read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "parent",
            "title",
            "description",
            "due_date",
            "priority",
            "completed",
            "recurrence",
            "subtasks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "parent", "subtasks", "created_at", "updated_at"]

    def validate_title(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("must not be empty")
        return value.strip()

    def validate_description(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("must not be empty")
        return value.strip()

    def validate_priority(self, value):
        allowed = [choice[0] for choice in Task.Priority.choices]
        if value not in allowed:
            raise serializers.ValidationError(f"must be one of {', '.join(allowed)}")
        return value

    def validate_completed(self, value):
        if not isinstance(value, bool):
            raise serializers.ValidationError("must be a boolean")
        return value