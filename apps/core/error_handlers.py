"""Safe error handlers for web and JSON API routes (OWASP API8:2023)."""
from django.http import JsonResponse
from django.shortcuts import render


def _wants_json(request) -> bool:
    if request.path.startswith("/api/"):
        return True
    accept = (request.headers.get("Accept") or "").lower()
    if "application/json" in accept:
        return True
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _json_error(detail: str, status: int) -> JsonResponse:
    response = JsonResponse({"ok": False, "detail": detail}, status=status)
    response["Cache-Control"] = "no-store"
    return response


def handler403(request, exception=None):
    if _wants_json(request):
        return _json_error("Forbidden: access denied.", 403)
    return render(request, "403.html", status=403)


def handler404(request, exception=None):
    if _wants_json(request):
        return _json_error("Not found.", 404)
    return render(request, "404.html", status=404)


def handler500(request):
    if _wants_json(request):
        return _json_error("Internal server error.", 500)
    return render(request, "500.html", status=500)
