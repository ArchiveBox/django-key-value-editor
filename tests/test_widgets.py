import os
from pathlib import Path

from django import forms
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.template import RequestContext, Template
from django.urls import path
from playwright.sync_api import expect, sync_playwright

from django_key_value_editor.fields import config_field
from django_key_value_editor.widgets import KeyValueWidget, restore_masked_config_values

PROPERTIES = {
    "SESSION_COOKIE_NAME": {
        "type": "string",
        "title": "Cookie name",
        "examples": ["sessionid"],
        "description": "Name sent to the browser.",
        "docs_url": "https://docs.djangoproject.com/en/5.2/ref/settings/#session-cookie-name",
        "pattern": "^[a-zA-Z0-9_]+$",
    },
    "SESSION_COOKIE_AGE": {
        "type": "integer",
        "title": "Session lifetime",
        "description": "Lifetime in seconds.",
        "minimum": 0,
        "maximum": 2592000,
        "multipleOf": 1,
        "default": 1209600,
    },
    "SESSION_COOKIE_SAMESITE": {"title": "SameSite policy", "type": "string", "default": "Lax", "enum": ["Strict", "Lax", "None"]},
    "SESSION_COOKIE_SECURE": {
        "title": "Secure cookie",
        "default": False,
        "type": "boolean",
        "description": "Send the cookie over HTTPS only.",
    },
    "SECRET_KEY": {
        "type": "string",
        "title": "Secret key",
        "description": "Signs session data.",
        "writeOnly": True,
        "examples": [settings.SECRET_KEY],
        "default": settings.SECRET_KEY,
    },
    "PASSWORD_RESET_TIMEOUT": {"type": "integer", "title": "Reset link expires after", "unit": "s", "default": 259200},
    "FILE_UPLOAD_MAX_MEMORY_SIZE": {"type": "integer", "title": "Memory limit", "unit": "B", "default": 2621440},
    "LANGUAGES_BIDI": {
        "type": "array",
        "title": "Right-to-left languages",
        "items": {"enum": sorted({*settings.LANGUAGES_BIDI, "ku", "ps"})},
    },
}


SCHEMA = {"type": "object", "properties": PROPERTIES}


def is_sensitive(key):
    return key == "SECRET_KEY"


class SessionForm(forms.Form):
    config = forms.JSONField(widget=KeyValueWidget(schema=SCHEMA, can_remove=True))


class UploadForm(forms.Form):
    config = forms.JSONField(widget=KeyValueWidget(schema=SCHEMA))


def sessions(request, prefix=None):
    saved = (
        {"FILE_UPLOAD_PERMISSIONS": "0644", "DATA_UPLOAD_MAX_MEMORY_SIZE": 9007199254740993, "MEDIA_ROOT": ""}
        if prefix
        else {key: getattr(settings, key) for key in PROPERTIES}
    )
    form_class = UploadForm if prefix else SessionForm
    form = form_class(request.POST or None, prefix=prefix, initial={"config": saved})
    if form.is_valid():
        config = restore_masked_config_values(form.cleaned_data["config"], saved, is_sensitive=is_sensitive)
        if "SECRET_KEY" in saved:
            assert config.pop("SECRET_KEY", None) == saved["SECRET_KEY"]
        return JsonResponse(config)
    template = Template("""
        <!doctype html>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Django settings</title>
        <style>
            body { font: 16px system-ui; margin: 24px; color: #233548; }
            h1 { font-size: 22px; margin: 0 0 18px; }
            button[type=submit] { background: #417690; color: white; border: 0; border-radius: 4px; padding: 6px 16px; }
        </style>
        {{ form.media }}
        <h1>Django settings</h1>
        <form method="post">{% csrf_token %}{{ form.config }}<p><button type="submit">Save</button></p></form>
    """)
    return HttpResponse(template.render(RequestContext(request, {"form": form})))


def panels(request):
    if request.method == "POST":
        return JsonResponse({key: request.POST[key] for key in PROPERTIES if key in request.POST})
    sections = [
        (
            "Sessions",
            {
                "SESSION_COOKIE_NAME": PROPERTIES["SESSION_COOKIE_NAME"],
                "SESSION_COOKIE_AGE": {
                    **PROPERTIES["SESSION_COOKIE_AGE"],
                    "unit": "s",
                    "description": "How long the browser keeps the session cookie.",
                },
                "SESSION_COOKIE_SAMESITE": {
                    **PROPERTIES["SESSION_COOKIE_SAMESITE"],
                    "description": "Controls when the browser includes the cookie in requests from other sites.",
                },
                "SESSION_COOKIE_SECURE": PROPERTIES["SESSION_COOKIE_SECURE"],
                "SESSION_EXPIRE_AT_BROWSER_CLOSE": {"title": "Sign out when the browser closes", "type": "boolean", "default": False},
                "SESSION_SAVE_EVERY_REQUEST": {
                    "title": "Save on every request",
                    "type": "boolean",
                    "description": "Refresh the session expiry even when the session data stays the same.",
                    "default": False,
                },
            },
        ),
        ("File uploads", {"FILE_UPLOAD_MAX_MEMORY_SIZE": PROPERTIES["FILE_UPLOAD_MAX_MEMORY_SIZE"]}),
        ("Passwords", {"PASSWORD_RESET_TIMEOUT": {**PROPERTIES["PASSWORD_RESET_TIMEOUT"], "maximum": 604800}}),
        ("Languages", {"LANGUAGES_BIDI": PROPERTIES["LANGUAGES_BIDI"]}),
    ]
    plugins = [
        {
            "name": title.lower().replace(" ", "-"),
            "label": title,
            "selected": i == 0,
            "config_fields": [config_field(key, schema, getattr(settings, key)) for key, schema in properties.items()],
        }
        for i, (title, properties) in enumerate(sections)
    ]
    template = Template("""
        <!doctype html>
        {% load static %}
        <title>Django settings</title>
        <style>body { margin: 20px; }</style>
        <link rel="stylesheet" href="{% static 'django_key_value_editor/config.css' %}">
        <link rel="stylesheet" href="{% static 'plugins/config-quantity.css' %}">
        <script defer src="{% static 'plugins/config-quantity.js' %}"></script>
        <script defer src="{% static 'plugins/config.js' %}"></script>
        <form method="post">{% csrf_token %}
            {% include "django_key_value_editor/plugin_config_grid.html" %}
            <p><button type="submit">Save</button></p>
        </form>
    """)
    return HttpResponse(template.render(RequestContext(request, {"plugin_groups": [{"field_name": "settings", "plugins": plugins}]})))


urlpatterns = [path("", sessions), path("uploads/", sessions, {"prefix": "uploads"}), path("settings/", panels)]


def test_settings_panels(live_server):
    images = Path(os.getenv("SCREENSHOT_DIR", "screenshots"))
    images.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1240, "height": 800})
        page.goto(live_server.url + "/settings/")
        page.get_by_role("tab", name="Sessions").click()
        page.locator("#id_SESSION_COOKIE_SECURE").check()
        page.locator(".config-quantity-value:visible").fill("7")
        page.get_by_role("tab", name="Sessions").click()
        page.screenshot(path=images / "panels.png", animations="disabled")
        page.get_by_role("tab", name="File uploads").click()
        expect(page.locator("[name=FILE_UPLOAD_MAX_MEMORY_SIZE]")).to_have_value(str(settings.FILE_UPLOAD_MAX_MEMORY_SIZE))
        page.get_by_role("searchbox").fill("Reset link")
        expect(page.get_by_role("tab", name="Passwords")).to_have_attribute("aria-selected", "true")
        page.get_by_role("button", name="Save").click()
        assert '"SESSION_COOKIE_AGE": "604800"' in page.locator("body").inner_text()
        browser.close()


def test_session_settings(live_server):
    images = Path(os.getenv("SCREENSHOT_DIR", "screenshots"))
    images.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 920, "height": 750})
        page.goto(live_server.url)
        assert settings.SECRET_KEY not in page.content()
        expect(page.locator("input[type=password]")).to_have_value("")
        expect(page.locator(".kv-key:visible")).to_have_count(0)
        lifetime = page.locator(".key-value-row").nth(1)
        expect(lifetime.locator(":scope > label")).to_have_text("Session lifetime")
        expect(lifetime.locator(".plugin-config-help")).to_have_text("Lifetime in seconds.")
        details = lifetime.locator("details")
        expect(details.locator("code").first).to_be_hidden()
        details.locator("summary").click()
        expect(details.locator("code")).to_have_text(["SESSION_COOKIE_AGE", "1209600", "1209600"])
        expect(details.locator("code").first).to_be_visible()
        age = page.locator(".kv-value").nth(1)
        expect(age).to_have_value(str(settings.SESSION_COOKIE_AGE))
        expect(age).to_have_attribute("type", "number")
        expect(lifetime.locator("input[type=range]")).to_have_value(str(settings.SESSION_COOKIE_AGE))
        expect(page.get_by_role("link", name="Documentation")).to_have_attribute("href", PROPERTIES["SESSION_COOKIE_NAME"]["docs_url"])
        expect(page.locator(".kv-value").first).to_have_attribute("placeholder", "sessionid")
        page.get_by_role("switch").check()
        page.get_by_role("listbox").select_option(["ar", "he"])
        page.get_by_role("heading").click()
        page.screenshot(path=images / "settings.png", full_page=True, animations="disabled")
        age.fill("-1")
        age.blur()
        expect(age).to_have_attribute("title", "Must be at least 0")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.locator("body").evaluate("body => body.scrollWidth <= body.clientWidth")
        page.screenshot(path=images / "mobile.png", full_page=True, animations="disabled")
        lifetime.locator("input[type=range]").fill("86400")
        expect(age).to_have_value("86400")
        expect(age).to_have_attribute("title", "")
        page.locator("[data-add-config-row]").click()
        # Reassign a custom value to an enum and preserve invalid input until corrected.
        page.locator(".kv-key").last.fill("COOKIE_POLICY")
        page.locator(".kv-value").last.fill("Always")
        page.locator(".kv-key").last.fill("SESSION_COOKIE_SAMESITE")
        expect(page.locator(".kv-value").last).to_have_attribute("title", "Must be one of: Strict, Lax, None")
        page.locator("[data-remove-config-row]").last.click()
        page.locator(".kv-value").nth(2).select_option("Strict")
        reset = page.locator(".key-value-row").nth(5)
        reset.locator("select").select_option(label="hours")
        expect(reset.locator("input[type=number]")).to_have_value("72")
        reset.locator("input[type=number]").fill("24")
        memory = page.locator(".key-value-row").nth(6)
        memory.locator("select").select_option(label="MiB")
        memory.locator("input[type=number]").fill("8")
        # Show the same settings after correcting the lifetime and choosing display units.
        page.set_viewport_size({"width": 920, "height": 750})
        page.get_by_role("heading").click()
        page.screenshot(path=images / "units.png", full_page=True, animations="disabled")
        page.locator("[data-add-config-row]").click()
        expect(page.locator(".kv-key").last).to_be_focused()
        page.locator(".kv-key").last.fill("SESSION_SAVE_EVERY_REQUEST")
        page.locator(".kv-value").last.fill("true")
        with page.expect_response(live_server.url + "/") as response:
            page.get_by_role("button", name="Save").click()
        assert response.value.json() == {
            "SESSION_COOKIE_NAME": settings.SESSION_COOKIE_NAME,
            "SESSION_COOKIE_AGE": 86400,
            "SESSION_COOKIE_SAMESITE": "Strict",
            "SESSION_COOKIE_SECURE": True,
            "SESSION_SAVE_EVERY_REQUEST": True,
            "LANGUAGES_BIDI": ["ar", "he"],
            "PASSWORD_RESET_TIMEOUT": 86400,
            "FILE_UPLOAD_MAX_MEMORY_SIZE": 8388608,
        }


def test_masked_values():
    saved = {"SECRET_KEY": settings.SECRET_KEY}
    assert restore_masked_config_values({}, saved, is_sensitive=is_sensitive) == {}
    assert restore_masked_config_values({"SECRET_KEY": ""}, saved, is_sensitive=is_sensitive) == saved


def test_prefixed_json_field(live_server):
    # Large JSON numbers and numeric-looking strings must survive an unrelated
    # edit through the browser even when JavaScript would change their type.
    original = {"FILE_UPLOAD_PERMISSIONS": "0644", "DATA_UPLOAD_MAX_MEMORY_SIZE": 9007199254740993, "MEDIA_ROOT": ""}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(live_server.url + "/uploads/")
        expect(page.locator("[data-remove-config-row]")).to_have_count(0)
        page.get_by_role("button", name="+ Add row").click()
        page.get_by_role("button", name="Remove row").click()
        editor = page.locator(".key-value-editor")
        editor.evaluate("editor => editor.setConfigRow('MEDIA_ROOT', '')")
        editor.evaluate("editor => editor.setConfigRow('FILE_UPLOAD_TEMP_DIR', '/tmp')")
        expect(page.locator(".kv-value").last).to_have_value("/tmp")
        expect(page.locator("[data-remove-config-row]")).to_have_count(0)
        editor.evaluate("editor => editor.setConfigRow('FILE_UPLOAD_TEMP_DIR', '')")
        expect(page.locator(".kv-key")).to_have_count(3)
        keys = page.locator(".kv-key:visible")
        expect(keys).to_have_count(3)
        expect(keys.first).to_have_value("FILE_UPLOAD_PERMISSIONS")
        keys.first.fill("FILE_UPLOAD_DIRECTORY_PERMISSIONS")
        keys.first.blur()
        original["FILE_UPLOAD_DIRECTORY_PERMISSIONS"] = original.pop("FILE_UPLOAD_PERMISSIONS")
        page.locator("[data-add-config-row]").click()
        page.locator(".kv-key").last.fill("FILE_UPLOAD_MAX_MEMORY_SIZE")
        page.locator(".config-quantity-unit").last.select_option("B")
        page.locator(".config-quantity-value").last.fill(str(settings.FILE_UPLOAD_MAX_MEMORY_SIZE))
        images = Path(os.getenv("SCREENSHOT_DIR", "screenshots"))
        images.mkdir(parents=True, exist_ok=True)
        page.locator(".config-quantity-unit").last.select_option("MiB")
        expect(page.locator(".key-value-row").last.locator(".kv-key")).to_be_hidden()
        expect(page.locator(".key-value-row").last.locator("label")).to_have_text("Memory limit")
        page.locator(".key-value-row").last.locator("summary").click()
        page.locator(".key-value-editor").screenshot(path=images / "custom.png", animations="disabled")
        expect(page.locator("[data-remove-config-row]")).to_have_count(1)
        with page.expect_response(live_server.url + "/uploads/") as response:
            page.get_by_role("button", name="Save").click()
        assert response.value.json() == {**original, "FILE_UPLOAD_MAX_MEMORY_SIZE": settings.FILE_UPLOAD_MAX_MEMORY_SIZE}


def test_config_widget_reuses_schema_markup_without_reusing_values():
    widget = KeyValueWidget(schema=SCHEMA, excluded_keys=frozenset({"SESSION_COOKIE_NAME"}))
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
            page.locator("[data-remove-config-row]").nth(3).click()
            page.locator("[data-add-config-row]").click()
            page.locator(".kv-key").last.fill("CUSTOM")
            page.locator(".kv-value").last.fill(raw)
            page.locator(".kv-key").last.fill("SESSION_COOKIE_SECURE")
            expect(page.get_by_role("switch")).to_be_checked(checked=expected)
            with page.expect_response(live_server.url + "/") as response:
                page.get_by_role("button", name="Save").click()
            assert response.value.status == 200
            assert response.value.json()["SESSION_COOKIE_SECURE"] is expected
        browser.close()


def test_replace_values(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(live_server.url)
        editor = page.locator(".key-value-editor")
        editor.evaluate("editor => editor.replaceValues({SECRET_KEY: '', SESSION_COOKIE_SECURE: true, ' upload_path ': '/tmp'})")
        expect(editor.locator(".kv-key:visible")).to_have_count(1)
        expect(editor.locator(".kv-key:visible")).to_have_value(" upload_path ")
        expect(editor.locator("label:visible")).to_have_text(["Secret key", "Secure cookie"])
        switch = editor.locator(".key-value-row").nth(1)
        switch.locator("summary").click()
        expect(switch.locator("details code")).to_have_text(["SESSION_COOKIE_SECURE", "true", "false"])
        expect(page.get_by_role("switch", name="Secure cookie")).to_be_checked()
        with page.expect_response(live_server.url + "/") as response:
            page.get_by_role("button", name="Save").click()
        assert response.value.json() == {"SESSION_COOKIE_SECURE": True, " upload_path ": "/tmp"}
        browser.close()
