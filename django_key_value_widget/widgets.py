import json
from collections.abc import Callable, Mapping
from typing import ClassVar, TypedDict

from django import forms
from django.forms.renderers import BaseRenderer
from django.http import QueryDict
from django.utils.html import json_script
from django.utils.safestring import SafeString, mark_safe


class ConfigOption(TypedDict, total=False):
    type: str | list[str]
    description: str
    enum: list[object]
    pattern: str
    minimum: int | float
    maximum: int | float


class KeyValueWidget(forms.Widget):
    """Edit a JSON object as key-value rows with optional field metadata."""

    lazy_options = False

    class Media:
        css: ClassVar = {"all": ["django_key_value_widget/key-value-editor.css"]}
        js: ClassVar = [forms.Script("django_key_value_widget/key-value-editor.js", defer=True)]

    def __init__(
        self,
        attrs=None,
        *,
        options: Mapping[str, ConfigOption] | None = None,
        is_sensitive: Callable[[str], bool] | None = None,
        excluded_keys: frozenset[str] = frozenset(),
    ):
        super().__init__(attrs)
        self.excluded_keys = excluded_keys
        self.is_sensitive = is_sensitive
        self.datalist_options, self.config_options_script = self.render_options(options, excluded_keys)

    @classmethod
    def render_options(cls, options, excluded_keys):
        # Django copies a declared widget for each form. Render public metadata
        # once here and leave IDs, values and stored secrets to render().
        visible = {
            key: {name: value for name, value in opt.items() if name in ConfigOption.__annotations__}
            for key, opt in (options or {}).items()
            if key.upper() not in excluded_keys
        }
        datalist_options = "\n".join(
            f'<option value="{cls._escape(key)}">{cls._escape(opt.get("description", "")[:60] or opt.get("type", ""))}</option>'
            for key, opt in sorted(visible.items())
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

        # Inserting the datalist from a focus event can crash Chromium while
        # it is opening the native suggestions for a newly added row.
        html = f'''
        <div id="{widget_id}_container" class="key-value-editor" style="width: 100%; max-width: none;">
            {"<noscript>" if self.lazy_options else ""}<datalist id="{widget_id}_keys">
                {self.datalist_options}
            </datalist>{"</noscript>" if self.lazy_options else ""}
            <div id="{widget_id}_rows" class="key-value-rows">
        '''

        # Render existing key-value pairs
        for key, val in data.items():
            val_str = json.dumps(val) if not isinstance(val, str) else val
            html += self._render_row(widget_id, key, val_str, original_json=json.dumps(val))

        # Always add one empty row for new entries
        html += self._render_row(widget_id, "", "")

        html += f'''
            </div>
            <div style="display: flex; gap: 8px; align-items: center; margin-top: 8px;">
                <button type="button" data-add-config-row
                        style="padding: 4px 12px; cursor: pointer; background: #417690; color: white; border: none; border-radius: 4px;">
                    + Add Row
                </button>
            </div>
            <input type="hidden" name="{self._escape(name)}" id="{widget_id}" value="">
            {self.config_options_script}
        </div>
        '''
        return mark_safe(html)

    def _render_row(self, widget_id: str, key: str, value: str, original_json: str | None = None) -> str:
        # The stored value must stay out of both the input and the JSON
        # used for unchanged rows. Restore blank masks on the server.
        is_sensitive = self.is_sensitive and self.is_sensitive(key)
        has_value = bool(value)
        if is_sensitive:
            input_type = "password"
            rendered_value = ""
            placeholder = "•••••• (saved)" if has_value else "value (will be saved write-only)"
            extra_attrs = ' autocomplete="off" data-sensitive="1"' + (' data-had-value="1"' if has_value else "")
        else:
            input_type = "text"
            rendered_value = self._escape(value)
            placeholder = "value"
            extra_attrs = ""
        original_attr = f' data-original-json="{self._escape(original_json)}"' if original_json is not None and not is_sensitive else ""
        return f'''
            <div class="key-value-row" style="margin-bottom: 6px;"{original_attr}>
                <div class="kv-inputs" style="display: flex; gap: 8px; align-items: center;">
                    <input type="text" class="kv-key" value="{self._escape(key)}" placeholder="KEY" list="{widget_id}_keys"
                           style="flex: 1; padding: 6px 8px; border: 1px solid light-dark(#ccc, var(--line, #475569)); border-radius: 4px; font-family: monospace; font-size: 12px;">
                    <input type="{input_type}" class="kv-value" value="{rendered_value}" placeholder="{self._escape(placeholder)}"{extra_attrs}
                           style="flex: 2; padding: 6px 8px; border: 1px solid light-dark(#ccc, var(--line, #475569)); border-radius: 4px; font-family: monospace; font-size: 12px;">
                    <datalist class="kv-value-options"></datalist>
                    <button type="button" data-remove-config-row
                            style="padding: 4px 10px; cursor: pointer; background: #ba2121; color: white; border: none; border-radius: 4px; font-weight: bold;">−</button>
                </div>
                <div class="kv-help" style="margin-top: 4px; font-size: 11px; color: light-dark(#666, var(--muted, #cbd5e1)); font-style: italic;"></div>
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
