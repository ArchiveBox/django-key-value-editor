# django-key-value-editor

[![Tests](https://github.com/ArchiveBox/django-key-value-editor/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-key-value-editor/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🗝️ **Give people a settings form they can edit without writing JSON.** A JSON Schema describes each setting’s name, type and allowed values. Use it for a searchable settings page or a single dictionary saved through a Django form.

- **Find a setting** by searching across tabs, or link directly to a field such as `#id_SESSION_COOKIE_SECURE`.
- **Choose the right control.** Show switches for yes/no options, dropdowns for choices, sliders for bounded numbers and multiple selections for lists of choices.
- **Compare values.** Show readable names and descriptions first. Expand **Details** for the key, current value and default.
- **Edit limits in familiar units.** Set a duration in hours or an upload limit in MiB while storing seconds or bytes.
- **Keep saved secrets private.** Show a blank password input and preserve the saved value until someone replaces it.

![Django session settings with searchable tabs, a lifetime slider and switches](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/panels.png)

- **Settings panels** group related options into tabs. [Build fields with `config_field()`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py#L101) and pass `plugin_groups` to [the panel template](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/django_key_value_editor/plugin_config_grid.html).
- **JSON fields** show the saved values by name. Choose **+ Add row** to enter a custom key.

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

- **+ Add row** suggests keys from `properties`. Pick a known setting to get its usual control, or enter a custom key and value.
- `can_remove=True` lets people remove saved entries. By default, only new rows have a remove button.

![Editable custom keys and a file upload limit with its details expanded](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/custom.png)

- Set `additionalProperties` to `false` in the schema to limit new rows to listed keys. Validate submitted values in the Django form.
- `unit` accepts `s`, `ms` or `B`. Users can choose display units while the stored values keep their original units.

![Choosing hours for the reset link and MiB for file uploads](https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/units.png)

- Set `writeOnly` to `true` for a secret. Use `docs_url` for a link to the setting’s documentation.
- `restore_masked_config_values` preserves an existing secret when the input stays blank. Deleting the row removes the key.

The editor highlights values outside the allowed range as people type. For a session lifetime, set `minimum` to `0` to flag negative durations.

<img src="https://raw.githubusercontent.com/ArchiveBox/django-key-value-editor/main/docs/images/mobile.png" alt="A negative session lifetime highlighted on a phone-sized screen" width="390">

[Django widgets](https://docs.djangoproject.com/en/5.2/ref/forms/widgets/) · [Schema and masked values](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py) · django-jsonform ([PyPI](https://pypi.org/project/django-jsonform/), [GitHub](https://github.com/bhch/django-jsonform))

[ArchiveBox settings fields](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/core/templatetags/core_tags.py) · [Admin forms](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/base_models/admin.py)

## API Reference

[`django_key_value_editor/plugin_config_grid.html`](#django_key_value_editorplugin_config_gridhtml) · [`plugins/config_field.html`](#pluginsconfig_fieldhtml) · [`plugins/config_editor.html`](#pluginsconfig_editorhtml) · [`config_field`](#config_field) · [`KeyValueWidget`](#keyvaluewidget) · [`restore_masked_config_values`](#restore_masked_config_values)

### `django_key_value_editor/plugin_config_grid.html`

Include the [settings panels](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/django_key_value_editor/plugin_config_grid.html) inside a form.
Pass `plugin_groups` with a `field_name` and a `plugins` list per group. Each panel needs a `name`, `label` and
`config_fields` built with [`config_field`](#config_field). Set `selected` on the first panel to display.

Load the [panel assets](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py#L141) for tabs, search and units. The browser updates the form controls
as people edit. Your view validates and saves the submitted values.

### `plugins/config_field.html`

Extend the [field template](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/plugins/config_field.html) to customize `label`, `widget` or `help`.
Override the panel's `fields` block to choose a different template for individual settings.

### `plugins/config_editor.html`

Use the [text editor](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/templates/plugins/config_editor.html) for multiline settings.
It replaces the `widget` block with a text area and keeps the field’s label and help text.

### `config_field`

[`from django_key_value_editor.fields import config_field`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/fields.py#L42)

Call once per setting in your view to build the `config_fields` list for a settings panel.

The JSON Schema property selects a control and supplies its label and default. The control displays `current_value`.
When the form is submitted, read the value under `input_name` or, by default, `config_key`, then validate and save it.

[Build a Sessions tab](https://github.com/ArchiveBox/django-key-value-editor/blob/main/tests/test_widgets.py#L101-L155) with an editable duration. Pass `plugin_groups` to the panel template.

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

### `KeyValueWidget`

[`from django_key_value_editor.widgets import KeyValueWidget`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/widgets.py#L14)

Use this widget on a Django `JSONField` to edit a saved dictionary as rows of settings.

Django renders the saved values using labels and controls from `schema`. The browser collects edits into a single
JSON field for validation on submit. Set `can_remove=True` to allow deleting saved rows. For secrets marked
`writeOnly`, call [`restore_masked_config_values`](#restore_masked_config_values) before saving.

Pass `excluded_keys` to leave settings managed elsewhere out of the editor. The widget omits them from the submitted dictionary.

```python
widget = KeyValueWidget(
    schema=schema,
    excluded_keys=frozenset({"DATABASES"}),
    is_sensitive=lambda key: key == "SECRET_KEY",
)
```

### `restore_masked_config_values`

[`from django_key_value_editor.widgets import restore_masked_config_values`](https://github.com/ArchiveBox/django-key-value-editor/blob/main/django_key_value_editor/widgets.py#L170)

Call after validating a settings form and before saving it. Pass the submitted dictionary as `config` and the old values as `stored`.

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
