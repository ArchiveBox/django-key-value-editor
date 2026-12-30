import json
from collections.abc import Callable, Mapping
from typing import Any, ClassVar

from django import forms
from django.forms.renderers import BaseRenderer
from django.http import QueryDict
from django.utils.html import json_script
from django.utils.safestring import SafeString, mark_safe


class KeyValueWidget(forms.Widget):
    """Edit a JSON object as key-value rows with optional field metadata."""

    lazy_options = False

    class Media:
        css: ClassVar = {"all": ["django_key_value_editor/key-value-editor.css"]}
        js: ClassVar = [forms.Script("django_key_value_editor/key-value-editor.js", defer=True)]

    def __init__(
        self,
        attrs=None,
        *,
        schema: Mapping[str, Any] | None = None,
        is_sensitive: Callable[[str], bool] | None = None,
        excluded_keys: frozenset[str] = frozenset(),
    ):
        super().__init__(attrs)
        self.excluded_keys = excluded_keys
        self.is_sensitive = is_sensitive
        self.schema = schema or {}
        self.datalist_options, self.config_options_script = self.render_options(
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
            if prop.get("writeOnly") or (is_sensitive and is_sensitive(key)):
                visible[key] = {"writeOnly": True, "title": prop.get("title", ""), "description": prop.get("description", "")}
            else:
                visible[key] = prop
        datalist_options = "\n".join(
            f'<option value="{cls._escape(key)}">{cls._escape(str(prop.get("title") or prop.get("description") or prop.get("type", ""))[:60])}</option>'
            for key, prop in sorted(visible.items())
        )
        return datalist_options, json_script(visible)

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
        <div id="{widget_id}_container" class="key-value-editor"{" data-closed" if closed else ""}>
            {"<noscript>" if self.lazy_options else ""}<datalist id="{widget_id}_keys">
                {self.datalist_options}
            </datalist>{"</noscript>" if self.lazy_options else ""}
            <div id="{widget_id}_rows" class="key-value-rows">
        '''

        # Render existing key-value pairs
        for key, val in data.items():
            val_str = json.dumps(val) if not isinstance(val, str) else val
            html += self._render_row(widget_id, key, val_str, original_json=json.dumps(val))

        html += f'''
            </div>
            <template>{self._render_row(widget_id, "", "")}</template>
            <button type="button" data-add-config-row>+ Add row</button>
            <input type="hidden" name="{self._escape(name)}" id="{widget_id}" value="">
            {self.config_options_script}
        </div>
        '''
        return mark_safe(html)

    def _render_row(self, widget_id: str, key: str, value: str, original_json: str | None = None) -> str:
        # The stored value must stay out of both the input and the JSON
        # used for unchanged rows. Restore blank masks on the server.
        prop = self.schema.get("properties", {}).get(key, {})
        is_sensitive = (isinstance(prop, Mapping) and prop.get("writeOnly")) or (self.is_sensitive and self.is_sensitive(key))
        has_value = bool(value)
        if is_sensitive:
            input_type = "password"
            rendered_value = ""
            placeholder = "Leave blank to keep current value" if has_value else "Value"
            extra_attrs = ' autocomplete="off" data-sensitive="1"' + (' data-had-value="1"' if has_value else "")
        else:
            input_type = "text"
            rendered_value = self._escape(value)
            placeholder = "value"
            extra_attrs = ""
        original_attr = f' data-original-json="{self._escape(original_json)}"' if original_json is not None and not is_sensitive else ""
        return f'''
            <div class="key-value-row"{original_attr}>
                <div class="kv-inputs">
                    <input type="{"hidden" if original_json is not None else "text"}" class="kv-key" value="{self._escape(key)}" placeholder="Key" aria-label="Key" list="{widget_id}_keys">
                    <div class="kv-control">
                        <input type="{input_type}" class="kv-value" aria-label="Value" value="{rendered_value}" placeholder="{self._escape(placeholder)}"{extra_attrs}>
                    </div>
                    <button type="button" data-remove-config-row aria-label="Remove row">−</button>
                </div>
                <div class="kv-help"></div>
            </div>
        '''

    @staticmethod
    def _escape(s: object) -> str:
        """Escape HTML special chars in attribute values."""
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
    """Keep stored values for submitted write-only masks, not removed keys."""

    return {
        key: stored[key] if key in stored and value in (None, "", "********") and is_sensitive(key) else value
        for key, value in config.items()
    }
