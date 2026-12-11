import json
import ast
import html

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
ALWAYS_NOTIFY_ORGS = ["PHX Airfield Ops", "PHX Fire"]
ACTIVE_STATUS = "on"
RECIPIENT_SEPARATOR = "; "   # change to ", " if your mail action wants commas


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _parse(value):
    """Accept a dict, list, JSON string, Ruby-hash string or Python-literal
    string and return the real Python object."""
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    try:
        # Workato Ruby hash stringification: {"a"=>"b", "c"=>nil}
        return json.loads(text.replace("=>", ":").replace(":nil", ":null"))
    except Exception:
        pass
    try:
        return ast.literal_eval(text)
    except Exception:
        return text


def _as_list(value):
    """Normalise into a list of dicts. Unwraps common Workato / ArcGIS shapes."""
    value = _parse(value)
    if value is None:
        return []
    if isinstance(value, dict):
        for key in ("features", "records", "list", "items", "rows", "data", "contacts"):
            if isinstance(value.get(key), list):
                return [_parse(v) for v in value[key]]
        return [value]
    if isinstance(value, list):
        return [_parse(v) for v in value]
    return []


def _get(record, *keys):
    """Case-insensitive field lookup; also looks inside ArcGIS 'attributes'."""
    if not isinstance(record, dict):
        return ""
    sources = [record]
    if isinstance(record.get("attributes"), dict):
        sources.insert(0, record["attributes"])
    for src in sources:
        lowered = {str(k).lower(): v for k, v in src.items()}
        for key in keys:
            v = lowered.get(key.lower())
            if v not in (None, ""):
                return v
    return ""


def _norm(value):
    return str(value or "").strip().lower()


def _e(value):
    return html.escape(str(value if value not in (None, "") else "-"))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(input):
    debug = []

    # ---- Asset ----
    asset_raw = _parse(input.get("Asset"))
    if isinstance(asset_raw, list):
        asset_raw = asset_raw[0] if asset_raw else {}
    asset = asset_raw if isinstance(asset_raw, dict) else {}

    vendor = _get(asset, "vendor")
    asset_name = _get(asset, "asset")
    asset_id = _get(asset, "id_number")
    category = _get(asset, "category")
    asset_status = _get(asset, "status")

    # ---- Issues ----
    issues = [i for i in _as_list(input.get("IssueLog")) if isinstance(i, dict)]

    # Fallback vendor from issue log if the asset has none
    if not vendor and issues:
        vendor = _get(issues[0], "vendor_issue")

    # ---- Contacts / recipients ----
    contacts = [c for c in _as_list(input.get("Email")) if isinstance(c, dict)]
    target_orgs = {_norm(o) for o in ALWAYS_NOTIFY_ORGS}
    if vendor:
        target_orgs.add(_norm(vendor))

    recipients, seen = [], set()
    skipped_inactive = skipped_org = 0
    for c in contacts:
        org = _norm(_get(c, "organization"))
        status = _norm(_get(c, "status"))
        email = str(_get(c, "email")).strip()
        if not email:
            continue
        if status != ACTIVE_STATUS:
            skipped_inactive += 1
            continue
        if org not in target_orgs:
            skipped_org += 1
            continue
        if email.lower() not in seen:
            seen.add(email.lower())
            recipients.append(email)

    # ---- Email body ----
    inspection_link = ""
    issue_rows = []
    for i in issues:
        url = _get(i, "url")
        if url and not inspection_link:
            inspection_link = url
        issue_rows.append(
            "<tr>"
            f"<td>{_e(_get(i, 'issue_cat'))}</td>"
            f"<td>{_e(_get(i, 'issue_type'))}</td>"
            f"<td>{_e(_get(i, 'issue_status'))}</td>"
            f"<td>{_e(_get(i, 'issue_comment'))}</td>"
            "</tr>"
        )

    td = 'style="padding:4px 8px;border:1px solid #ccc;"'
    th = 'style="padding:4px 8px;border:1px solid #ccc;background:#eee;text-align:left;"'

    issue_table = (
        f'<table style="border-collapse:collapse;font-family:Arial,sans-serif;font-size:13px;">'
        f"<tr><th {th}>Category</th><th {th}>Issue</th><th {th}>Status</th><th {th}>Comment</th></tr>"
        + "".join(issue_rows).replace("<td>", f"<td {td}>")
        + "</table>"
        if issue_rows else "<p>No issue details were provided.</p>"
    )

    link_html = (
        f'<p><a href="{html.escape(inspection_link, quote=True)}">Open Inspection</a></p>'
        if inspection_link else "<p>Inspection link not available.</p>"
    )

    body = (
        '<div style="font-family:Arial,sans-serif;font-size:14px;">'
        "<p>An inspection issue has been recorded for the following asset:</p>"
        '<table style="border-collapse:collapse;font-size:13px;">'
        f"<tr><th {th}>Vendor</th><td {td}>{_e(vendor)}</td></tr>"
        f"<tr><th {th}>Asset Name</th><td {td}>{_e(asset_name)}</td></tr>"
        f"<tr><th {th}>Asset ID</th><td {td}>{_e(asset_id)}</td></tr>"
        f"<tr><th {th}>Category</th><td {td}>{_e(category)}</td></tr>"
        f"<tr><th {th}>Status</th><td {td}>{_e(asset_status)}</td></tr>"
        "</table>"
        "<h3>Issue Summary</h3>"
        f"{issue_table}"
        f"{link_html}"
        "</div>"
    )

    debug.append(f"EmailInputType={type(_parse(input.get('Email'))).__name__}")
    debug.append(f"ContactsReceived={len(contacts)}")
    debug.append(f"Recipients={len(recipients)}")
    debug.append(f"SkippedInactive={skipped_inactive}")
    debug.append(f"SkippedOtherOrg={skipped_org}")
    debug.append(f"Vendor={vendor}")
    debug.append(f"Issues={len(issues)}")
    debug.append(f"TargetOrgs={sorted(target_orgs)}")

    return {
        "EmailUser": RECIPIENT_SEPARATOR.join(recipients),
        "EmailBody": body,
        "SendEmail": bool(recipients),
        "Debug": "; ".join(debug),
    }
