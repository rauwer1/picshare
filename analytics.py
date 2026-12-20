"""PicShare's aggregate visitor dashboard backed by Umami."""
import os
import time
from urllib.parse import urlsplit
from uuid import UUID

import requests
from flask import Blueprint, abort, current_app, render_template, request
from flask_login import current_user, login_required

analytics = Blueprint("analytics", __name__)
PERIODS = {"24h": 1, "7d": 7, "30d": 30}


def is_site_admin():
    admin_id = os.environ.get("PICSHARE_ADMIN_USER_ID", "").strip()
    return bool(admin_id and current_user.is_authenticated and str(current_user.id) == admin_id)


def umami_settings():
    public = os.environ.get("UMAMI_PUBLIC_URL", "").strip().rstrip("/")
    try:
        parsed = urlsplit(public)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            public = ""
        website = str(UUID(os.environ.get("UMAMI_WEBSITE_ID", "").strip()))
    except (ValueError, AttributeError):
        website = ""
    internal = os.environ.get("UMAMI_INTERNAL_URL", "").strip().rstrip("/") or public
    return public, website, internal


@analytics.app_context_processor
def analytics_context():
    public, website, _ = umami_settings()
    return {"analytics_admin": is_site_admin(),
            "umami_public": public if website else "", "umami_website": website}


def fetch_summary(period):
    public, website, internal = umami_settings()
    api_key = os.environ.get("UMAMI_API_KEY", "").strip()
    if not public or not website or not internal or not api_key:
        return None, "Аналитика пока не подключена."
    end = int(time.time() * 1000)
    start = end - PERIODS[period] * 86400000
    try:
        response = requests.get(f"{internal}/api/websites/{website}/stats",
                                params={"startAt": start, "endAt": end},
                                headers={"Authorization": f"Bearer {api_key}"},
                                timeout=5)
        response.raise_for_status()
        data = response.json()
        def number(key):
            value = data.get(key, 0)
            if isinstance(value, dict):
                value = value.get("value", 0)
            return max(0, int(value or 0))
        return {key: number(key) for key in ("visitors", "visits", "pageviews")}, None
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        current_app.logger.warning("Umami summary is unavailable")
        return None, "Не удалось получить статистику Umami. Попробуйте позже."


@analytics.route("/admin/analytics")
@login_required
def admin_analytics():
    if not is_site_admin():
        abort(403)
    period = request.args.get("period", "7d")
    if period not in PERIODS:
        period = "7d"
    stats, error = fetch_summary(period)
    return render_template("analytics.html", stats=stats, error=error, period=period)


@analytics.route("/privacy")
def privacy():
    public, website, _ = umami_settings()
    return render_template("privacy.html", analytics_enabled=bool(public and website))
