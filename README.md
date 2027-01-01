# django-key-value-editor

[![Tests](https://github.com/ArchiveBox/django-key-value-editor/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-key-value-editor/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🗝️ **Edit JSON settings in a Django form with readable names, descriptions and controls.**

- Search across tabs or link directly to a setting.
- Choose values with switches, dropdowns and sliders.
- Enter durations and file sizes in familiar units.
- Compare current values with defaults.
- Keep stored passwords hidden.

![Django session settings with searchable tabs, a lifetime slider and switches](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/panels.png)

- **Settings panels** group related options in tabs. [Field options](#config_field) · [Panel template](#django_key_value_editorplugin_config_gridhtml)
- **JSON fields** let people edit individual entries and add custom keys with **+ Add row**.

![A Django session settings form with typed fields and a masked secret key](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/settings.png)

1. **Install**

   ```sh
   uv add git+https://github.com/ArchiveBox/django-key-value-editor.git
   ```

2. **`settings.py`**

   ```python
   INSTALLED_APPS += ["django_key_value_editor"]
   ```

3. **`forms.py`**

   ```python
   from django import forms
   from django_key_value_editor.widgets import KeyValueWidget


   class SettingsForm(forms.Form):
       config = forms.JSONField(
           initial={"SESSION_COOKIE_SECURE": True},
           widget=KeyValueWidget(
               can_remove=True,
               schema={
                   "properties": {
                       "SESSION_COOKIE_SECURE": {
                           "title": "Secure cookie",
                           "description": "Send the cookie over HTTPS only.",
                           "type": "boolean",
                           "default": False,
                       },
                   }
               },
           ),
       )
   ```

4. **Form template**

   ```html
   {{ form.media }}
   <form method="post">
     {% csrf_token %}
     {{ form.as_p }}
     <button type="submit">Save</button>
   </form>
   ```

- **+ Add row** accepts a suggested setting or a custom key and value.
- `can_remove=True` adds a remove button to saved entries.

![Editable custom keys and a file upload limit with its details expanded](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/custom.png)

- Set `additionalProperties` to `false` in the schema to limit new rows to listed keys. Validate submitted values in the Django form.
- `unit` sets the saved unit to seconds (`s`), milliseconds (`ms`) or bytes (`B`).

![Choosing hours for the reset link and MiB for file uploads](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/units.png)

- Set `writeOnly` to `true` for a secret. Use `docs_url` for a link to the setting’s documentation.
- `restore_masked_config_values` preserves an existing secret when the input stays blank. Deleting the row removes the key.

The editor highlights values outside the allowed range as people type.

<img src="https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/mobile.png" alt="A negative session lifetime highlighted on a phone-sized screen" width="390">

[Django widgets](https://docs.djangoproject.com/en/5.2/ref/forms/widgets/) · [Schema and masked values](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py) · django-jsonform ([PyPI](https://pypi.org/project/django-jsonform/), [GitHub](https://github.com/bhch/django-jsonform))

[ArchiveBox settings fields](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/core/templatetags/core_tags.py) · [Admin forms](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/base_models/admin.py)

## API Reference

[`django_key_value_editor/plugin_config_grid.html`](#django_key_value_editorplugin_config_gridhtml) · [`plugins/config_field.html`](#pluginsconfig_fieldhtml) · [`plugins/config_editor.html`](#pluginsconfig_editorhtml) · [`config_label`](#config_label) · [`schema_types`](#schema_types) · [`schema_enum`](#schema_enum) · [`jsonish`](#jsonish) · [`config_field`](#config_field) · [`render_config_field`](#render_config_field) · [`KeyValueWidget`](#keyvaluewidget) · [`restore_masked_config_values`](#restore_masked_config_values)

### `django_key_value_editor/plugin_config_grid.html`

Include the [settings panels](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/django_key_value_editor/plugin_config_grid.html) inside a form.
Pass `plugin_groups` with a `field_name` and a `plugins` list per group. Each panel needs a `name`, `label` and
`config_fields` built with `config_field`. Set `selected` on the first panel to display.

Load the [panel assets](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py) for tabs, search and units. The browser updates the form controls
as people edit. The Django view validates and saves the submitted values.

### `plugins/config_field.html`

Extend the [field template](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/plugins/config_field.html) to customize `label`, `widget` or `help`.
Override the panel's `fields` block to choose a different template for individual settings.

### `plugins/config_editor.html`

Use the [text editor](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/plugins/config_editor.html) for multiline settings.
It replaces the `widget` block with a text area and keeps the field’s label and help text.

### `config_label`

[`from django_key_value_editor.fields import config_label`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L13)

```python
def config_label(name: str) -> str: ...
```

### `schema_types`

[`from django_key_value_editor.fields import schema_types`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L22)

```python
def schema_types(schema: Mapping[str, Any]) -> list[str]: ...
```

### `schema_enum`

[`from django_key_value_editor.fields import schema_enum`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L31)

```python
def schema_enum(schema: Mapping[str, Any]): ...
```

### `jsonish`

[`from django_key_value_editor.fields import jsonish`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L36)

```python
def jsonish(value: Any) -> str: ...
```

### `config_field`

[`from django_key_value_editor.fields import config_field`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L42)

```python
def config_field(config_key, prop_schema, current_value, *, input_name=None, label=None, is_sensitive=False): ...
```

Call once per setting in the view to build the `config_fields` list for a settings panel.

The JSON Schema property selects a control and supplies its label and default. The control displays
`current_value`.
When the form is submitted, read the value under `input_name` or, by default, `config_key`, then validate and
save it.

[Build a Sessions tab](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py) with an editable duration. Pass `plugin_groups` to the panel template.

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

### `render_config_field`

[`from django_key_value_editor.fields import render_config_field`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L167)

```python
def render_config_field(values, *, templates=("plugins/config_field.html",), context=None, cache=True, **extra): ...
```

Return HTML for a settings row. Pass the result of [`config_field`](#config_field) under the `field` key in `values`.

Set `cache=False` for private values. Custom templates receive the surrounding template context when supplied.

### `KeyValueWidget`

[`from django_key_value_editor.widgets import KeyValueWidget`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/widgets.py#L14)

```python
class KeyValueWidget(forms.Widget):
    def __init__(
        self,
        attrs=None,
        *,
        can_remove: bool = False,
        schema: Mapping[str, Any] | None = None,
        is_sensitive: Callable[[str], bool] | None = None,
        excluded_keys: frozenset[str] = frozenset(),
    ): ...

    @classmethod
    def render_options(cls, properties, excluded_keys, is_sensitive): ...

    def render(
        self, name: str, value: object, attrs: Mapping[str, str] | None = None, renderer: BaseRenderer | None = None
    ) -> SafeString: ...

    def value_from_datadict(self, data: QueryDict | Mapping[str, object], files: object, name: str) -> str: ...
```

Use this widget on a Django `JSONField` to edit a saved dictionary as rows of settings.

Django renders the saved values using labels and controls from `schema`. The browser collects edits into a single
JSON field for validation on submit. Set `can_remove=True` to allow deleting saved rows. For secrets marked
`writeOnly`, call [`restore_masked_config_values`](#restore_masked_config_values) before saving.

Pass `excluded_keys` to leave settings managed elsewhere out of the editor. The widget omits them from the
submitted dictionary.

```python
widget = KeyValueWidget(
    schema=schema,
    excluded_keys=frozenset({"DATABASES"}),
    is_sensitive=lambda key: key == "SECRET_KEY",
)
```

### `restore_masked_config_values`

[`from django_key_value_editor.widgets import restore_masked_config_values`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/widgets.py#L181)

```python
def restore_masked_config_values(config, stored, *, is_sensitive: Callable[[str], bool]): ...
```

Call after validating a settings form and before saving it. Pass the submitted dictionary as `config` and the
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
