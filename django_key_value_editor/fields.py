import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

from django.conf import settings
from django.template import engines
from django.template.loader import render_to_string
from django.utils.translation import get_language


def config_label(name: str) -> str:
    acronyms = {"api", "css", "fps", "html", "http", "https", "id", "json", "pdf", "ssl", "ui", "url", "urls"}
    words = name.replace("_", " ").split()
    return " ".join(
        word.upper() if word.lower() in acronyms else (word.capitalize() if index == 0 else word.lower())
        for index, word in enumerate(words)
    )


def schema_types(schema: Mapping[str, Any]) -> list[str]:
    if "anyOf" in schema:
        return [kind for option in schema["anyOf"] for kind in schema_types(option)]
    raw_type = schema.get("type") or "string"
    if isinstance(raw_type, list):
        return [str(item) for item in raw_type]
    return [str(raw_type)]


def schema_enum(schema: Mapping[str, Any]):
    items = schema.get("items")
    return schema.get("enum") or (items.get("enum") if isinstance(items, Mapping) else None)


def jsonish(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, default=str)


def config_field(config_key, prop_schema, current_value, *, input_name=None, label=None, is_sensitive=False):
    """Call once per setting in the view to build the `config_fields` list for a settings panel.

    The JSON Schema property selects a control and supplies its label and default. The control displays
    `current_value`.
    When the form is submitted, read the value under `input_name` or, by default, `config_key`, then validate and
    save it.

    [Build a Sessions tab](tests/test_widgets.py) with an editable duration. Pass `plugin_groups` to the panel template.

    ```python
    from django.conf import settings
    from django_key_value_editor.fields import config_field

    age = config_field(
        "SESSION_COOKIE_AGE",
        {"title": "Session lifetime", "type": "integer", "minimum": 0, "maximum": 2592000, "unit": "s"},
        settings.SESSION_COOKIE_AGE,
    )
    sessions = {"name": "sessions", "label": "Sessions", "selected": True, "config_fields": [age]}
    plugin_groups = [{"field_name": "settings", "plugins": [sessions]}]
    ```
    """
    input_name = input_name or config_key
    if "anyOf" in prop_schema:
        prop_schema = {**next((part for part in prop_schema["anyOf"] if part.get("type") != "null"), {}), **prop_schema}
    types = schema_types(prop_schema)
    enum = schema_enum(prop_schema)
    default_value = prop_schema.get("default", "")
    fallback_key = prop_schema.get("x-fallback")
    default_display = f"{{{fallback_key}}}" if fallback_key else default_value
    is_sensitive = is_sensitive or bool(prop_schema.get("writeOnly"))
    input_value = "" if is_sensitive else jsonish(current_value)
    field_kind = "text"
    input_type = "text"
    options = []

    if is_sensitive:
        input_type = "password"
    elif "boolean" in types:
        field_kind = "boolean"
        input_value = "true" if bool(current_value) else "false"
    elif isinstance(enum, list) and enum:
        field_kind = "select"
        options = [
            {
                "value": str(option),
                "json": json.dumps(option),
                "label": str(option),
                "selected": str(option) in {str(item) for item in current_value}
                if "array" in types and isinstance(current_value, list)
                else str(option) == str(current_value),
            }
            for option in enum
        ]
    elif "integer" in types or "number" in types:
        field_kind = "number"
        input_type = "number"
    elif "array" in types or "object" in types:
        field_kind = "json"
        input_value = "" if is_sensitive else json.dumps(current_value, indent=2, sort_keys=True, default=str)
    else:
        input_value = "" if current_value is None else str(current_value)

    description = str(prop_schema.get("description") or "").strip()
    quantity_kind = ""
    unit = "s"
    quantity_format = "base"
    if field_kind == "number":
        unit = prop_schema.get("unit", "")
        if unit:
            quantity_kind = "bytes" if unit == "B" else "duration"
        else:
            unit = "s"

    placeholder = str((prop_schema.get("examples") or [None])[0] or input_value or jsonish(default_value))
    return {
        "key": config_key,
        "json_rows": max(3, min(16, input_value.count("\n") + 1)) if field_kind == "json" else None,
        "label": label or prop_schema.get("title") or config_label(config_key),
        "input_name": input_name,
        "kind": field_kind,
        "unit": unit,
        "quantity_kind": quantity_kind,
        "quantity_format": quantity_format,
        "input_type": input_type,
        "value": input_value,
        "checked": bool(current_value),
        "options": options,
        "multiple": "array" in types and bool(enum),
        "description": description,
        "default": "" if is_sensitive else jsonish(default_display),
        "current": "configured"
        if is_sensitive and current_value
        else (("" if current_value is None else str(current_value)) if "string" in types else jsonish(current_value)),
        "is_sensitive": is_sensitive,
        "step": str(prop_schema.get("multipleOf") or ("any" if "number" in types else "1")),
        "minimum": prop_schema.get("minimum"),
        "maximum": prop_schema.get("maximum"),
        "pattern": prop_schema.get("pattern"),
        "type_label": " / ".join(types),
        "placeholder": "" if is_sensitive else placeholder,
        "range_max": prop_schema.get("maximum", 100 * 1024**3 if quantity_kind == "bytes" else (86400000 if unit == "ms" else 86400)),
        "exclusive_minimum": prop_schema.get("exclusiveMinimum"),
    }


@lru_cache(maxsize=1024)
def _config_field_template(engine, names):
    from django.template.backends.django import Template

    # Most keys have no override. Resolve that fallback once, rather than
    # constructing/copying TemplateDoesNotExist exceptions for every field on
    # every settings page. The engine key isolates template configurations.
    return Template(engine.engine.select_template(names), engine)


@lru_cache(maxsize=2048)
def _render_stock_config_field(field_template, values_json, language):
    # Only the bundled generic field and its explicit scalar inputs qualify.
    # Never cache a request, form or context. Language belongs in the
    # key because Django localizes numeric attributes during rendering.
    return field_template.render(json.loads(values_json))


def render_config_field(values, *, templates=("plugins/config_field.html",), context=None, cache=True, **extra):
    """Return HTML for a settings row. Pass the result of `config_field` under the `field` key in `values`.

    Set `cache=False` for private values. Custom templates receive the surrounding template context when supplied.
    """
    if (
        cache
        and not settings.DEBUG
        and len(settings.TEMPLATES) == 1
        and settings.TEMPLATES[0]["BACKEND"] == "django.template.backends.django.DjangoTemplates"
    ):
        field_template = _config_field_template(engines["django"], templates)
        if Path(field_template.origin.name) == Path(__file__).parent / "templates/plugins/config_field.html":
            serialized = json.dumps(values, ensure_ascii=False)
            # Arbitrarily large user configuration must not occupy an LRU slot.
            if len(serialized) <= 16384:
                return _render_stock_config_field(field_template, serialized, get_language())
            return field_template.render(values)
    return render_to_string(templates, {**(context.flatten() if context is not None else {}), **extra, **values})
