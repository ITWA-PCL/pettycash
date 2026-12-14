"""
In-App System Blueprint Loader, Safe Markdown Renderer & Admin-Only Views (v2.16.0 Section I / ข้อ 15).
"""
import html
import re
from datetime import datetime, timezone as dt_timezone
from pathlib import Path
from typing import Any, Dict, List

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.rate_limit import rate_limit
from apps.accounts.views import can_view_audit_and_blueprint
from apps.core.audit import log_event, record_transaction_log
from apps.core.ciam_agent import CIAM_FRAMEWORK_VERSION

BLUEPRINT_FILES = (
    ("01-architecture.md", "01. System Architecture"),
    ("02-business-flows.md", "02. Business & Security Flows"),
    ("03-functions-catalog.md", "03. Functions & Endpoints Catalog"),
    ("04-data-and-api.md", "04. Data Models, API Matrix & RBAC"),
    ("05-decisions-and-gotchas.md", "05. Architecture Decisions & Gotchas"),
)


def _blueprint_dir() -> Path:
    return Path(settings.BASE_DIR) / "docs" / "blueprint"


def _format_inline(text: str) -> str:
    escaped = html.escape(text, quote=True)
    code_tokens: List[str] = []

    def _stash_code(match: re.Match) -> str:
        code_tokens.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{len(code_tokens) - 1}\x00"

    escaped = re.sub(r"`([^`]+)`", _stash_code, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    for idx, token in enumerate(code_tokens):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", token)
    return escaped


def _is_table_separator(line: str) -> bool:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return False
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c or "") for c in cells)


def _split_table_row(line: str) -> List[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def render_blueprint_markdown(markdown_text: str) -> str:
    """Render trusted repository blueprint markdown into safe HTML with Mermaid blocks."""
    lines = markdown_text.splitlines()
    out: List[str] = []
    i = 0
    total = len(lines)

    while i < total:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            code_lines: List[str] = []
            while i < total and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < total:
                i += 1
            body = html.escape("\n".join(code_lines), quote=False)
            if lang == "mermaid":
                out.append(f'<div class="mermaid">{body}</div>')
            else:
                out.append(f"<pre><code>{body}</code></pre>")
            continue

        if stripped == "---":
            out.append("<hr>")
            i += 1
            continue

        heading_match = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            out.append(f"<h{level}>{_format_inline(heading_match.group(2))}</h{level}>")
            i += 1
            continue

        if stripped.startswith(">"):
            quote_lines: List[str] = []
            while i < total and lines[i].strip().startswith(">"):
                quote_lines.append(_format_inline(lines[i].strip().lstrip(">").strip()))
                i += 1
            out.append(f"<blockquote>{'<br>'.join(quote_lines)}</blockquote>")
            continue

        if stripped.startswith("|") and (i + 1) < total and _is_table_separator(lines[i + 1]):
            headers = _split_table_row(line)
            i += 2
            rows: List[List[str]] = []
            while i < total and lines[i].strip().startswith("|"):
                rows.append(_split_table_row(lines[i]))
                i += 1
            th_html = "".join(f"<th>{_format_inline(cell)}</th>" for cell in headers)
            body_html = "".join(
                "<tr>" + "".join(f"<td>{_format_inline(cell)}</td>" for cell in row) + "</tr>"
                for row in rows
            )
            out.append(f"<table><thead><tr>{th_html}</tr></thead><tbody>{body_html}</tbody></table>")
            continue

        if re.match(r"^[-*]\s+", stripped):
            items: List[str] = []
            while i < total and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                items.append(f"<li>{_format_inline(item_text)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < total and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{_format_inline(item_text)}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue

        para_lines: List[str] = []
        while (
            i < total
            and lines[i].strip()
            and not lines[i].strip().startswith(("```", "#", ">", "---", "|"))
            and not re.match(r"^[-*]\s+", lines[i].strip())
            and not re.match(r"^\d+\.\s+", lines[i].strip())
        ):
            para_lines.append(_format_inline(lines[i].strip()))
            i += 1
        out.append(f"<p>{'<br>'.join(para_lines)}</p>")

    return "\n".join(out)


def load_blueprint_payload(include_html: bool = False) -> Dict[str, Any]:
    base_dir = _blueprint_dir()
    sections: List[Dict[str, Any]] = []
    latest_mtime = 0.0

    for filename, default_title in BLUEPRINT_FILES:
        file_path = base_dir / filename
        if not file_path.is_file():
            continue
        content = file_path.read_text(encoding="utf-8")
        stat = file_path.stat()
        latest_mtime = max(latest_mtime, stat.st_mtime)
        updated_iso = datetime.fromtimestamp(stat.st_mtime, tz=dt_timezone.utc).isoformat()
        first_heading = next(
            (ln.lstrip("#").strip() for ln in content.splitlines() if ln.strip().startswith("#")),
            default_title,
        )
        item: Dict[str, Any] = {
            "slug": filename.removesuffix(".md"),
            "filename": filename,
            "title": first_heading,
            "content": content,
            "updated_at": updated_iso,
            "has_mermaid": "```mermaid" in content,
            "line_count": len(content.splitlines()),
        }
        if include_html:
            item["html"] = render_blueprint_markdown(content)
        sections.append(item)

    last_updated_iso = (
        datetime.fromtimestamp(latest_mtime, tz=dt_timezone.utc).isoformat()
        if latest_mtime
        else timezone.now().isoformat()
    )
    return {
        "application_name": "Petty Cash",
        "app_code": "pettycash",
        "framework_version": CIAM_FRAMEWORK_VERSION,
        "last_updated_at": last_updated_iso,
        "section_count": len(sections),
        "sections": sections,
    }


def build_blueprint_export_markdown() -> tuple[str, str]:
    payload = load_blueprint_payload(include_html=False)
    today_str = timezone.localdate().strftime("%Y%m%d")
    filename = f"PETTYCASH_SYSTEM_BLUEPRINT_{today_str}.md"
    parts = [
        f"# Petty Cash — System Blueprint ({CIAM_FRAMEWORK_VERSION})",
        f"- Generated: {timezone.now().isoformat()}",
        f"- Sections: {payload['section_count']}",
        "",
    ]
    for sec in payload["sections"]:
        parts.append(sec["content"].rstrip())
        parts.append("")
        parts.append("---")
        parts.append("")
    return "\n".join(parts).strip() + "\n", filename


def system_blueprint_api(request):
    """GET /api/v1/system/blueprint (Admin-Only RBAC - Section 15.2)."""
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    if not request.user.is_authenticated or not can_view_audit_and_blueprint(request.user):
        return JsonResponse({"detail": "Forbidden: Administrator access required"}, status=403)

    payload = load_blueprint_payload(include_html=False)
    record_transaction_log(
        category="system_blueprint",
        action="VIEW_SYSTEM_BLUEPRINT",
        status="info",
        message=f"ผู้ดูแล '{request.user.username}' เปิดดู System Blueprint API",
        details={"section_count": payload["section_count"], "via": "api"},
        triggered_by=f"user:{request.user.username}",
        request=request,
    )
    log_event(request.user, "VIEW_SYSTEM_BLUEPRINT", "docs/blueprint", "API")
    response = JsonResponse(payload)
    response["Cache-Control"] = "no-store"
    return response


@rate_limit("blueprint_export", limit=15, window=60, methods=("GET",), per_user=True)
def system_blueprint_export_api(request):
    """GET /api/v1/system/blueprint/export (Admin-Only Markdown Export - Section 15.2)."""
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    if not request.user.is_authenticated or not can_view_audit_and_blueprint(request.user):
        return JsonResponse({"detail": "Forbidden: Administrator access required"}, status=403)

    markdown_body, filename = build_blueprint_export_markdown()
    record_transaction_log(
        category="system_blueprint",
        action="EXPORT_SYSTEM_BLUEPRINT",
        status="info",
        message=f"ผู้ดูแล '{request.user.username}' ส่งออกเอกสาร System Blueprint ({filename})",
        details={"filename": filename},
        triggered_by=f"user:{request.user.username}",
        request=request,
    )
    log_event(request.user, "EXPORT_SYSTEM_BLUEPRINT", filename, "Markdown Export")
    response = HttpResponse(markdown_body, content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


@login_required
def system_blueprint_view(request):
    """GET /settings/system/blueprint/ (Admin-Only UI Viewer - Section 15.3)."""
    if not can_view_audit_and_blueprint(request.user):
        return HttpResponseForbidden("สำหรับผู้ดูแลระบบเท่านั้น")

    payload = load_blueprint_payload(include_html=True)
    record_transaction_log(
        category="system_blueprint",
        action="VIEW_SYSTEM_BLUEPRINT",
        status="info",
        message=f"ผู้ดูแล '{request.user.username}' เปิดดูหน้า System Blueprint",
        details={"section_count": payload["section_count"], "via": "ui"},
        triggered_by=f"user:{request.user.username}",
        request=request,
    )
    log_event(request.user, "VIEW_SYSTEM_BLUEPRINT", "docs/blueprint", "UI")
    response = render(request, "core/system_blueprint.html", {"blueprint": payload})
    response["Cache-Control"] = "no-store"
    return response
