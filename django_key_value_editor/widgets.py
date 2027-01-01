import json
from collections.abc import Callable, Mapping
from typing import Any, ClassVar

from django import forms
from django.forms.renderers import BaseRenderer
from django.http import QueryDict
from django.utils.html import json_script
from django.utils.safestring import SafeString, mark_safe

from .fields import config_field, config_label, render_config_field


class KeyValueWidget(forms.Widget):
    """Use this widget on a Django `JSONField` to edit a saved dictionary as rows of settings.

    Django renders the saved values using labels and controls from `schema`. The browser collects edits into a single
    JSON field for validation on submit. Set `can_remove=True` to allow deleting saved rows. For secrets marked
    `writeOnly`, call `restore_masked_config_values` before saving.

    Pass `excluded_keys` to leave settings managed elsewhere out of the editor. The widget omits them from the
    submitted dictionary.

    ```python
    widget = KeyValueWidget(
        schema=schema,
        excluded_keys=frozenset({"DATABASES"}),
        is_sensitive=lambda key: key == "SECRET_KEY",
    )
    ```
    """

    lazy_options = False

    class Media:
        css: ClassVar = {
            "all": ["django_key_value_editor/config.css", "plugins/config-quantity.css", "django_key_value_editor/key-value-editor.css"]
        }
        js: ClassVar = [
            forms.Script(path, defer=True) for path in ("plugins/config-quantity.js", "django_key_value_editor/key-value-editor.js")
        ]

    def __init__(
        self,
        attrs=None,
        *,
        can_remove: bool = False,
        schema: Mapping[str, Any] | None = None,
        is_sensitive: Callable[[str], bool] | None = None,
        excluded_keys: frozenset[str] = frozenset(),
    ):
        super().__init__(attrs)
        self.can_remove = can_remove
        self.excluded_keys = excluded_keys
        self.is_sensitive = is_sensitive
        self.schema = schema or {}
        self.datalist_options, self.config_options_script, self.properties = self.render_options(
            self.schema.get("properties", {}), excluded_keys, is_sensitive
        )

    @classmethod
    def render_options(cls, properties, excluded_keys, is_sensitive):
        # Django copies widgets per form. Only the schema is reusable across
        # requests. Defaults and examples can themselves contain credentials.
        visible = {}
        for key, prop in properties.items():
            if key.upper() in excluded_keys or not isinstance(prop, Mapping):
                continue
            # Rows added after page load must use the same readable name as saved rows.
            title = prop.get("title") or config_label(key)
            if prop.get("writeOnly") or (is_sensitive and is_sensitive(key)):
                visible[key] = {"writeOnly": True, "title": title, "description": prop.get("description", "")}
            else:
                visible[key] = {**prop, "title": title}
        datalist_options = "\n".join(
            f'<option value="{cls._escape(key)}">{cls._escape(str(prop.get("title") or prop.get("description") or prop.get("type", ""))[:60])}</option>'
            for key, prop in sorted(visible.items())
        )
        return datalist_options, json_script(visible), visible

    def _parse_value(self, value: object) -> dict[str, object]:
        # Parse JSON value to dict
        if value is None:
            return {}
        if isinstance(value, str):
            try:
                parsed = json.loads(value) if value else {}
            except json.JSONDecodeError:
                return {}
            return parsed if isinstance(parsed, dict) else {}
        if isinstance(value, Mapping):
            return {str(key): item for key, item in value.items()}
        return {}

    def render(
        self,
        name: str,
        value: object,
        attrs: Mapping[str, str] | None = None,
        renderer: BaseRenderer | None = None,
    ) -> SafeString:
        data = {key: item for key, item in self._parse_value(value).items() if key.upper() not in self.excluded_keys}

        widget_id = self._escape(attrs.get("id", name) if attrs else name)

        closed = self.schema.get("additionalProperties") is False
        html = f'''
        <div id="{widget_id}_container" class="key-value-editor"{" data-closed" if closed else ""}{" data-can-remove" if self.can_remove else ""}>
            {"<noscript>" if self.lazy_options else ""}<datalist id="{widget_id}_keys">
                {self.datalist_options}
            </datalist>{"</noscript>" if self.lazy_options else ""}
            <div id="{widget_id}_rows" class="key-value-rows plugin-config-grid">
        '''

        # Render existing key-value pairs
        for index, (key, val) in enumerate(data.items()):
            html += self._render_row(widget_id, key, val, index)

        html += f'''
            </div>
            <template>{self._render_row(widget_id, "", "")}</template>
            <button type="button" data-add-config-row>+ Add row</button>
            <input type="hidden" name="{self._escape(name)}" id="{widget_id}" value="">
            {self.config_options_script}
        </div>
        '''
        return mark_safe(html)

    def _render_row(self, widget_id, key, value, index=None):
        # The JSON field and regular Django settings forms share the same template.
        # Only the hidden JSON field is submitted, so its children have no name.
        prop = self.properties.get(key, {})
        sensitive = bool(prop.get("writeOnly") or (self.is_sensitive and self.is_sensitive(key)))
        field = config_field(key, prop, value, input_name=f"{widget_id}_value_{index}", is_sensitive=sensitive)
        if not sensitive:
            if isinstance(value, (list, dict)) and field["kind"] != "select" or isinstance(value, str) and "\n" in value:
                field["kind"] = "json"
            if not prop and not isinstance(value, str):
                field["value"] = json.dumps(value)
            if field["kind"] == "select":
                # A saved value can predate a change to the schema. Showing the
                # first option instead would misrepresent the stored selection.
                choices = {option["value"] for option in field["options"]}
                for item in value if isinstance(value, list) else [value]:
                    if str(item) not in choices:
                        field["options"].append({"value": str(item), "label": str(item), "json": json.dumps(item), "selected": True})
            if field["kind"] == "boolean" and isinstance(value, str):
                field["checked"] = value.lower() in ("true", "1")
        return render_config_field(
            {
                "field": field,
                "widget_id": widget_id,
                "json_editor": True,
                "custom": key not in self.properties,
                "blank": index is None,
                "can_remove": self.can_remove,
                "saved": bool(value),
                "original_json": None if sensitive or index is None else json.dumps(value),
            },
            # Unknown keys can contain arbitrary private data.
            cache=index is None or (key in self.properties and not sensitive),
        )

    @staticmethod
    def _escape(s: object) -> str:
        # Escape HTML special characters in attribute values.
        if not s:
            return ""
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    def value_from_datadict(
        self,
        data: QueryDict | Mapping[str, object],
        files: object,
        name: str,
    ) -> str:
        value = data.get(name, "{}")
        return value if isinstance(value, str) else "{}"


def restore_masked_config_values(config, stored, *, is_sensitive: Callable[[str], bool]):
    """Call after validating a settings form and before saving it. Pass the submitted dictionary as `config` and the
    old values as `stored`.

    The returned dictionary keeps the previous value for a key marked by `is_sensitive` when the user leaves it blank
    or submits the mask. Removing the row removes the key.

    ```python
    from django_key_value_editor.widgets import restore_masked_config_values

    if form.is_valid():
        updated = restore_masked_config_values(
            form.cleaned_data["config"],
            stored,
            is_sensitive=lambda key: key == "SECRET_KEY",
        )
    ```
    """

    return {
        key: stored[key] if key in stored and value in (None, "", "********") and is_sensitive(key) else value
        for key, value in config.items()
    }
