import os
from pathlib import Path

from django import forms
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.template import RequestContext, Template
from django.urls import path
from playwright.sync_api import expect, sync_playwright

from django_key_value_widget.widgets import KeyValueWidget, restore_masked_config_values

OPTIONS = {
    "SESSION_COOKIE_NAME": {"type": "string", "description": "Cookie name.", "pattern": "^[a-zA-Z0-9_]+$"},
    "SESSION_COOKIE_AGE": {"type": "integer", "description": "Lifetime in seconds.", "minimum": 0},
    "SESSION_COOKIE_SAMESITE": {"type": "string", "enum": ["Strict", "Lax", "None"]},
    "SESSION_COOKIE_SECURE": {"type": "boolean", "description": "Send the cookie over HTTPS only."},
    "SECRET_KEY": {"type": "string", "description": "Signs session data."},
}


def is_sensitive(key):
    return key == "SECRET_KEY"


class SessionForm(forms.Form):
    config = forms.JSONField(widget=KeyValueWidget(options=OPTIONS, is_sensitive=is_sensitive))


def sessions(request, prefix=None):
    saved = (
        {"FILE_UPLOAD_PERMISSIONS": "0644", "DATA_UPLOAD_MAX_MEMORY_SIZE": 9007199254740993}
        if prefix
        else {key: getattr(settings, key) for key in OPTIONS}
    )
    form = SessionForm(request.POST or None, prefix=prefix, initial={"config": saved})
    if form.is_valid():
        config = restore_masked_config_values(form.cleaned_data["config"], saved, is_sensitive=is_sensitive)
        if "SECRET_KEY" in saved:
            assert config.pop("SECRET_KEY", None) == saved["SECRET_KEY"]
        return JsonResponse(config)
    template = Template("""
        <!doctype html>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Session settings</title>
        <style>
            body { font: 16px system-ui; margin: 24px; color: #233548; }
            h1 { font-size: 22px; margin: 0 0 18px; }
            button[type=submit] { background: #417690; color: white; border: 0; border-radius: 4px; padding: 6px 16px; }
        </style>
        {{ form.media }}
        <h1>Session settings</h1>
        <form method="post">{% csrf_token %}{{ form.config }}<p><button type="submit">Save</button></p></form>
    """)
    return HttpResponse(template.render(RequestContext(request, {"form": form})))


urlpatterns = [path("", sessions), path("uploads/", sessions, {"prefix": "uploads"})]


def test_session_settings(live_server):
    images = Path(os.getenv("SCREENSHOT_DIR", "screenshots"))
    images.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 920, "height": 750})
        page.goto(live_server.url)
        assert settings.SECRET_KEY not in page.content()
        expect(page.locator("input[type=password]")).to_have_value("")
        age = page.locator(".kv-value").nth(1)
        expect(age).to_have_value(str(settings.SESSION_COOKIE_AGE))
        page.screenshot(path=images / "settings.png", full_page=True)
        age.fill("-1")
        age.blur()
        expect(age).to_have_attribute("title", "Must be at least 0")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.locator("body").evaluate("body => body.scrollWidth <= body.clientWidth")
        page.screenshot(path=images / "mobile.png", full_page=True)
        age.fill("86400")
        expect(age).to_have_attribute("title", "")
        same_site = page.locator(".kv-value").nth(2)
        same_site.fill("Always")
        expect(same_site).to_have_attribute("title", "Must be one of: Strict, Lax, None")
        same_site.fill("Strict")
        page.locator(".kv-value").nth(3).fill("True")
        page.locator("[data-add-config-row]").click()
        expect(page.locator(".kv-key").last).to_be_focused()
        page.locator(".kv-key").last.fill("SESSION_SAVE_EVERY_REQUEST")
        page.locator(".kv-value").last.fill("true")
        page.locator("[data-remove-config-row]").nth(5).click()
        with page.expect_response(live_server.url + "/") as response:
            page.get_by_role("button", name="Save").click()
        assert response.value.json() == {
            "SESSION_COOKIE_NAME": settings.SESSION_COOKIE_NAME,
            "SESSION_COOKIE_AGE": 86400,
            "SESSION_COOKIE_SAMESITE": "Strict",
            "SESSION_COOKIE_SECURE": True,
            "SESSION_SAVE_EVERY_REQUEST": True,
        }


def test_masked_values():
    saved = {"SECRET_KEY": settings.SECRET_KEY}
    assert restore_masked_config_values({}, saved, is_sensitive=is_sensitive) == {}
    assert restore_masked_config_values({"SECRET_KEY": ""}, saved, is_sensitive=is_sensitive) == saved


def test_prefixed_json_field(live_server):
    # Large JSON numbers and numeric-looking strings must survive an unrelated
    # edit through the browser even when JavaScript would change their type.
    original = {"FILE_UPLOAD_PERMISSIONS": "0644", "DATA_UPLOAD_MAX_MEMORY_SIZE": 9007199254740993}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(live_server.url + "/uploads/")
        page.locator(".kv-key").last.fill("FILE_UPLOAD_MAX_MEMORY_SIZE")
        page.locator(".kv-value").last.fill(str(settings.FILE_UPLOAD_MAX_MEMORY_SIZE))
        with page.expect_response(live_server.url + "/uploads/") as response:
            page.get_by_role("button", name="Save").click()
        assert response.value.json() == {**original, "FILE_UPLOAD_MAX_MEMORY_SIZE": settings.FILE_UPLOAD_MAX_MEMORY_SIZE}


def test_config_widget_reuses_schema_markup_without_reusing_values():
    widget = KeyValueWidget(options=OPTIONS, excluded_keys=frozenset({"SESSION_COOKIE_NAME"}))
    first = widget.render("first", {"SESSION_COOKIE_AGE": 31})
    second = widget.render("second", {"SESSION_COOKIE_AGE": 47, "SESSION_COOKIE_NAME": "sessionid"})
    assert 'id="first_rows"' in first
    assert 'id="second_rows"' in second
    assert 'value="47"' in second
    assert 'value="31"' not in second
    assert "SESSION_COOKIE_NAME" not in second
    assert '"minimum": 0' in second
    assert '"enum": ["Strict", "Lax", "None"]' in second


def test_key_value_widget_accepts_common_boolean_spellings(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        for raw, expected in (("True", True), ("false", False), ("1", True), ("0", False)):
            page.goto(live_server.url)
            page.locator(".kv-value").nth(3).fill(raw)
            with page.expect_response(live_server.url + "/") as response:
                page.get_by_role("button", name="Save").click()
            assert response.value.status == 200
            assert response.value.json()["SESSION_COOKIE_SECURE"] is expected
        browser.close()
