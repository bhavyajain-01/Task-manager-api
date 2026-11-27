from django.shortcuts import render
import copy
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import Task
from .serializers import SubtaskSerializer, TaskSerializer

# In-memory store for Idempotency-Key:
# {idempotency_key: {"body": <copy of request.data>, "response": <response data>, "status": <int>}}
IDEMPOTENCY_STORE = {}


def error_response(code, message, details=None, http_status=status.HTTP_400_BAD_REQUEST):
    return Response(
        {
            "error": {
                "code": str(code),
                "message": str(message),
                "details": details if details is not None else [],
            }
        },
        status=http_status,
    )


def serializer_error_details(errors):
    details = []
    if isinstance(errors, dict):
        for field, messages in errors.items():
            if isinstance(messages, (list, tuple)):
                for msg in messages:
                    details.append({"field": str(field), "issue": str(msg)})
            elif isinstance(messages, dict):
                for nested_msg in serializer_error_details(messages):
                    details.append(nested_msg)
            else:
                details.append({"field": str(field), "issue": str(messages)})
    elif isinstance(errors, (list, tuple)):
        for item in errors:
            details.append({"field": "non_field_errors", "issue": str(item)})
    else:
        details.append({"field": "non_field_errors", "issue": str(errors)})
    return details


def _check_idempotency(request):
    key = request.headers.get("Idempotency-Key")
    if not key:
        return None, None

    body = copy.deepcopy(request.data)
    entry = IDEMPOTENCY_STORE.get(key)
    if entry is not None:
        if entry["body"] == body:
            return key, Response(entry["response"], status=entry["status"])
        return key, error_response(
            code="IDEMPOTENCY_CONFLICT",
            message="Idempotency-Key has already been used with a different request body",
            details=[{"field": "Idempotency-Key", "issue": "request body does not match previous request"}],
            http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    return key, None


def _store_idempotency(key, request, response):
    if key and 200 <= response.status_code < 300:
        IDEMPOTENCY_STORE[key] = {
            "body": copy.deepcopy(request.data),
            "response": copy.deepcopy(response.data),
            "status": response.status_code,
        }


class TaskPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    pagination_class = TaskPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ["completed", "priority"]
    search_fields = ["title", "description"]
    ordering_fields = ["due_date", "created_at", "priority", "title"]
    ordering = ["-created_at"]

    def _get_task_or_404(self, pk):
        try:
            return Task.objects.get(pk=pk), None
        except (Task.DoesNotExist, ValueError):
            return None, error_response(
                code="NOT_FOUND",
                message="Task not found",
                details=[{"field": "id", "issue": f"No task found with id '{pk}'"}],
                http_status=status.HTTP_404_NOT_FOUND,
            )

    def retrieve(self, request, *args, **kwargs):
        task, err = self._get_task_or_404(kwargs.get("pk"))
        if err:
            return err
        serializer = self.get_serializer(task)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def create(self, request, *args, **kwargs):
        idem_key, replay_or_conflict = _check_idempotency(request)
        if replay_or_conflict:
            return replay_or_conflict

        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="Validation failed",
                details=serializer_error_details(serializer.errors),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        self.perform_create(serializer)
        resp = Response(serializer.data, status=status.HTTP_201_CREATED)
        _store_idempotency(idem_key, request, resp)
        return resp

    def update(self, request, *args, **kwargs):
        task, err = self._get_task_or_404(kwargs.get("pk"))
        if err:
            return err

        partial = kwargs.pop("partial", False)
        serializer = self.get_serializer(task, data=request.data, partial=partial)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="Validation failed",
                details=serializer_error_details(serializer.errors),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        self.perform_update(serializer)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        task, err = self._get_task_or_404(kwargs.get("pk"))
        if err:
            return err

        self.perform_destroy(task)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["post"], url_path="from-text")
    def from_text(self, request):
        idem_key, replay_or_conflict = _check_idempotency(request)
        if replay_or_conflict:
            return replay_or_conflict

        raw_text = request.data.get("text") if isinstance(request.data, dict) else None
        if not isinstance(raw_text, str) or not raw_text.strip():
            return error_response(
                code="VALIDATION_ERROR",
                message="Validation failed",
                details=[{"field": "text", "issue": "must be a non-empty string"}],
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        # Lazy import so tasks/ai.py can be added independently
        from . import ai

        today = timezone.localdate()
        try:
            parsed_data = ai.parse_task_text(raw_text.strip(), today)
        except Exception as exc:
            return error_response(
                code="PARSER_ERROR",
                message="Failed to parse task text",
                details=[{"field": "text", "issue": str(exc)}],
                http_status=status.HTTP_502_BAD_GATEWAY,
            )

        serializer = TaskSerializer(data=parsed_data)
        if not serializer.is_valid():
            return error_response(
                code="INVALID_PARSER_OUTPUT",
                message="Parsed task data failed validation",
                details=serializer_error_details(serializer.errors),
                http_status=status.HTTP_502_BAD_GATEWAY,
            )

        task = serializer.save()
        resp = Response(TaskSerializer(task).data, status=status.HTTP_201_CREATED)
        _store_idempotency(idem_key, request, resp)
        return resp

    @action(detail=True, methods=["get", "post"], url_path="subtasks")
    def subtasks(self, request, pk=None):
        parent_task, err = self._get_task_or_404(pk)
        if err:
            return err

        if request.method == "GET":
            qs = parent_task.subtasks.all()
            serializer = SubtaskSerializer(qs, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        if parent_task.parent_id is not None:
            return error_response(
                code="SUBTASK_DEPTH_EXCEEDED",
                message="A task that is itself a subtask cannot have subtasks",
                details=[{"field": "parent", "issue": "subtasks cannot be nested further"}],
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = SubtaskSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="Validation failed",
                details=serializer_error_details(serializer.errors),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        subtask = serializer.save(parent=parent_task)
        return Response(SubtaskSerializer(subtask).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="breakdown")
    def breakdown(self, request, pk=None):
        idem_key, replay_or_conflict = _check_idempotency(request)
        if replay_or_conflict:
            return replay_or_conflict

        parent_task, err = self._get_task_or_404(pk)
        if err:
            return err

        if parent_task.parent_id is not None:
            return error_response(
                code="SUBTASK_DEPTH_EXCEEDED",
                message="A task that is itself a subtask cannot be broken down",
                details=[{"field": "parent", "issue": "subtasks cannot be broken down"}],
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        from . import ai

        try:
            items = ai.break_down_task(parent_task)
        except Exception as exc:
            return error_response(
                code="BREAKDOWN_ERROR",
                message="Failed to break down task",
                details=[{"field": "breakdown", "issue": str(exc)}],
                http_status=status.HTTP_502_BAD_GATEWAY,
            )

        if not isinstance(items, list) or len(items) == 0:
            return error_response(
                code="INVALID_BREAKDOWN_OUTPUT",
                message="Task breakdown returned no valid subtasks",
                details=[{"field": "breakdown", "issue": "expected a non-empty list of subtasks"}],
                http_status=status.HTTP_502_BAD_GATEWAY,
            )

        validated_serializers = []
        all_errors = []
        for idx, item in enumerate(items):
            item_serializer = SubtaskSerializer(data=item)
            if not item_serializer.is_valid():
                for err_item in serializer_error_details(item_serializer.errors):
                    err_item["field"] = f"[{idx}].{err_item['field']}"
                    all_errors.append(err_item)
            else:
                validated_serializers.append(item_serializer)

        if all_errors:
            return error_response(
                code="VALIDATION_ERROR",
                message="One or more generated subtasks failed validation; nothing was saved",
                details=all_errors,
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        created_subtasks = [s.save(parent=parent_task) for s in validated_serializers]
        resp = Response(SubtaskSerializer(created_subtasks, many=True).data, status=status.HTTP_201_CREATED)
        _store_idempotency(idem_key, request, resp)
        return resp
# Create your views here.
@action(detail=False, methods=["get"], url_path=r"priority/(?P<level>[^/.]+)")
def by_priority(self, request, level=None):
    allowed = [choice[0] for choice in Task.Priority.choices]
    if level not in allowed:
        return error_response(
            code="VALIDATION_ERROR",
            message="Invalid priority level",
            details=[{"field": "priority", "issue": f"must be one of {', '.join(allowed)}"}],
            http_status=status.HTTP_400_BAD_REQUEST,
        )

    qs = self.filter_queryset(self.get_queryset().filter(priority=level))
    page = self.paginate_queryset(qs)
    if page is not None:
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    serializer = self.get_serializer(qs, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)