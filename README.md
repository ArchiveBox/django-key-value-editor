# django-key-value-editor

[![Tests](https://github.com/ArchiveBox/django-key-value-editor/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-key-value-editor/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🗝️ Edit a JSON object as key-value rows in a Django form. Users can add, change and remove entries without typing JSON syntax.

An optional JSON Schema turns values into switches, dropdowns, sliders and masked inputs.

![A Django session settings form with typed fields and a masked secret key](docs/images/settings.png)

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
       config = forms.JSONField(widget=KeyValueWidget())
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

```mermaid
flowchart LR
    A["Stored JSON"] --> B["Editable rows"]
    C["JSON Schema"] --> B
    B --> D["Django JSONField"]
```

- `KeyValueWidget(schema=...)` selects controls from the schema’s `properties`.
- `additionalProperties: false` limits the editor to known keys. Validate submitted values in the Django form.
- `unit` accepts `s`, `ms` or `B`. Users can choose display units while the stored values keep their original units.

![Choosing hours for the reset link and MiB for file uploads](docs/images/units.png)

- `writeOnly: true` masks sensitive values.
- `restore_masked_config_values` preserves an existing secret when the input stays blank. Deleting the row removes the key.

<img src="docs/images/mobile.png" alt="A negative session lifetime highlighted on a phone-sized screen" width="390">

[Django widgets](https://docs.djangoproject.com/en/5.2/ref/forms/widgets/) · [Schema and masked values](tests/test_widgets.py) · [ArchiveBox settings editor](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/base_models/admin.py) · django-jsonform ([PyPI](https://pypi.org/project/django-jsonform/), [GitHub](https://github.com/bhch/django-jsonform))
