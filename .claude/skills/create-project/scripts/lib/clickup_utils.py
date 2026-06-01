"""
ClickUp API helpers for the Scaleshift CRM pipeline.
Replaces monday_utils.py — all functions use the ClickUp REST API v2.
"""
import json
import os
import ssl
import time
import urllib.parse
import urllib.request
import urllib.error

_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE

CLICKUP_API_URL = "https://api.clickup.com/api/v2"

# In-process cache: list_id → {field_name_lower: {id, type, options_by_name}}
_field_cache: dict = {}


# ── Auth & HTTP ────────────────────────────────────────────────────────────────

def _token() -> str:
    t = os.environ.get("CLICKUP_API_TOKEN", "")
    if not t:
        raise RuntimeError("CLICKUP_API_TOKEN not set in environment")
    return t


def _request(method: str, path: str, body: dict = None, params: dict = None) -> dict:
    url = f"{CLICKUP_API_URL}{path}"
    if params:
        qs = "&".join(
            f"{urllib.parse.quote(str(k))}={urllib.parse.quote(str(v))}"
            for k, v in params.items()
        )
        url = f"{url}?{qs}"

    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Authorization": _token(), "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, context=_ssl_ctx, timeout=20) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ClickUp API {method} {path} → {e.code}: {body_text}") from e


# ── Field definitions ──────────────────────────────────────────────────────────

def get_list_fields(list_id: str) -> dict:
    """
    Return custom field definitions for a list, keyed by lowercased field name.
    Each entry: {"id": str, "type": str, "options": {name_lower: orderindex_or_id}}
    Results cached in-process.
    """
    if list_id in _field_cache:
        return _field_cache[list_id]

    result = _request("GET", f"/list/{list_id}/field")
    fields = {}
    for f in result.get("fields", []):
        name_lower = (f.get("name") or "").lower().strip()
        if not name_lower:
            continue
        entry = {"id": f["id"], "type": f.get("type", "")}
        # Build option name → orderindex map for dropdown fields
        if f.get("type") == "drop_down":
            entry["options"] = {
                opt.get("name", "").lower(): opt.get("orderindex", 0)
                for opt in (f.get("type_config") or {}).get("options", [])
            }
        else:
            entry["options"] = {}
        fields[name_lower] = entry

    _field_cache[list_id] = fields
    return fields


def resolve_field_value(list_id: str, field_name: str, value):
    """
    Resolve a human-readable value to the format ClickUp expects for the field type.
    - text / url / email / phone: pass string as-is
    - number: pass numeric value as-is
    - drop_down: resolve option name → orderindex integer
    - date: pass Unix ms timestamp (if already int) or convert YYYY-MM-DD string
    """
    fields = get_list_fields(list_id)
    field = fields.get(field_name.lower(), {})
    ftype = field.get("type", "")

    if ftype == "drop_down" and isinstance(value, str):
        options = field.get("options", {})
        resolved = options.get(value.lower())
        if resolved is None:
            raise ValueError(f"Unknown option '{value}' for dropdown field '{field_name}'. Valid: {list(options.keys())}")
        return resolved

    if ftype == "date":
        if isinstance(value, str) and "-" in value:
            import datetime
            dt = datetime.datetime.strptime(value, "%Y-%m-%d")
            return int(dt.timestamp() * 1000)
        return int(value)

    return value


# ── Task queries ───────────────────────────────────────────────────────────────

def get_list_tasks(list_id: str, include_closed: bool = True) -> list:
    """Fetch all tasks from a list, handling pagination."""
    tasks = []
    page = 0
    while True:
        result = _request("GET", f"/list/{list_id}/task", params={
            "page": page,
            "include_closed": str(include_closed).lower(),
            "subtasks": "false",
        })
        batch = result.get("tasks", [])
        tasks.extend(batch)
        if result.get("last_page", True) or not batch:
            break
        page += 1
    return tasks


def find_task_by_field(list_id: str, field_name: str, value: str) -> dict | None:
    """
    Find the first task in a list whose custom field (by name) matches value.
    Case-insensitive string match.
    """
    fields = get_list_fields(list_id)
    field_id = fields.get(field_name.lower(), {}).get("id")
    if not field_id:
        raise ValueError(f"Field '{field_name}' not found in list {list_id}")

    value_lower = str(value).strip().lower()
    for task in get_list_tasks(list_id):
        for cf in task.get("custom_fields", []):
            if cf.get("id") == field_id:
                task_val = str(cf.get("value") or "").strip().lower()
                if task_val == value_lower:
                    return task
    return None


def find_task_by_email(list_id: str, email: str) -> dict | None:
    """Find a task by its Email custom field. Returns the task dict or None."""
    return find_task_by_field(list_id, "email", email.strip().lower())


def find_project_by_client_email(projects_list_id: str, email: str) -> dict | None:
    """Find a project task whose 'Client Email' custom field matches."""
    return find_task_by_field(projects_list_id, "client email", email.strip().lower())


# ── Task mutations ─────────────────────────────────────────────────────────────

def create_task(
    list_id: str,
    name: str,
    status: str,
    custom_fields: dict = None,
) -> str:
    """
    Create a task in a list. Returns the new task ID.

    custom_fields: {field_name: value} — values are resolved by type automatically.
    For dropdown fields, pass the option name as a string.
    """
    cf_payload = []
    if custom_fields:
        fields = get_list_fields(list_id)
        for field_name, value in custom_fields.items():
            field = fields.get(field_name.lower())
            if not field:
                print(f"Warning: field '{field_name}' not found in list {list_id} — skipping")
                continue
            resolved = resolve_field_value(list_id, field_name, value)
            cf_payload.append({"id": field["id"], "value": resolved})

    body = {"name": name, "status": status}
    if cf_payload:
        body["custom_fields"] = cf_payload

    result = _request("POST", f"/list/{list_id}/task", body=body)
    return result["id"]


def update_task_status(task_id: str, status: str) -> bool:
    """Update a task's status."""
    _request("PUT", f"/task/{task_id}", body={"status": status})
    return True


def set_custom_field(task_id: str, field_id: str, value) -> bool:
    """Set a single custom field value on a task."""
    _request("POST", f"/task/{task_id}/field/{field_id}", body={"value": value})
    return True


def set_custom_fields(task_id: str, list_id: str, field_values: dict) -> None:
    """
    Set multiple custom fields on a task.
    field_values: {field_name: value} — resolved by type automatically.
    """
    fields = get_list_fields(list_id)
    for field_name, value in field_values.items():
        field = fields.get(field_name.lower())
        if not field:
            print(f"Warning: field '{field_name}' not found in list {list_id} — skipping")
            continue
        resolved = resolve_field_value(list_id, field_name, value)
        set_custom_field(task_id, field["id"], resolved)


def append_to_text_field(task_id: str, list_id: str, field_name: str, new_text: str) -> bool:
    """Read current value of a text field, append new_text, write back."""
    fields = get_list_fields(list_id)
    field = fields.get(field_name.lower())
    if not field:
        raise ValueError(f"Field '{field_name}' not found in list {list_id}")

    task = _request("GET", f"/task/{task_id}")
    current = ""
    for cf in task.get("custom_fields", []):
        if cf.get("id") == field["id"]:
            current = str(cf.get("value") or "").strip()
            break

    separator = "\n\n---\n\n" if current else ""
    combined = current + separator + new_text
    return set_custom_field(task_id, field["id"], combined)


# ── Subtasks ───────────────────────────────────────────────────────────────────

def create_subtask(parent_task_id: str, list_id: str, name: str, status: str = "Not Started") -> str:
    """Create a subtask under a parent task. Returns the new task ID."""
    result = _request("POST", f"/list/{list_id}/task", body={
        "name": name,
        "status": status,
        "parent": parent_task_id,
    })
    return result["id"]


def get_subtasks(parent_task_id: str) -> list:
    """Return all subtasks for a parent task."""
    result = _request("GET", f"/task/{parent_task_id}", params={"include_subtasks": "true"})
    return result.get("subtasks") or []


# ── Convenience ────────────────────────────────────────────────────────────────

def today_ms() -> int:
    """Current date as Unix milliseconds (midnight UTC)."""
    import datetime
    today = datetime.datetime.now(datetime.timezone.utc).date()
    dt = datetime.datetime(today.year, today.month, today.day, tzinfo=datetime.timezone.utc)
    return int(dt.timestamp() * 1000)


def today_str() -> str:
    """Current date as YYYY-MM-DD string."""
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
