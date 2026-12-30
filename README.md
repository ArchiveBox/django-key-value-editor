# django-key-value-widget

[![Tests](https://github.com/ArchiveBox/django-key-value-widget/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-key-value-widget/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🗝️ Edit JSON objects in Django forms with autocomplete, type hints and write-only values. Each row represents one key and value. Pass your own options and choose which keys to mask.

![A Django session settings form with typed fields and a masked secret key](docs/images/settings.png)

```sh
uv add git+https://github.com/ArchiveBox/django-key-value-widget.git
```

```mermaid
flowchart LR
    A["Stored JSON"] --> B["Editable rows"]
    C["Field metadata"] --> B
    B --> D["Django JSONField"]
```

Add `"django_key_value_widget"` to `INSTALLED_APPS` and include `{{ form.media }}` in your template.

```python
from django import forms
from django_key_value_widget.widgets import KeyValueWidget, restore_masked_config_values


def is_sensitive(key):
    return key == "SECRET_KEY"


class SessionForm(forms.Form):
    config = forms.JSONField(
        widget=KeyValueWidget(
            options={
                "SESSION_COOKIE_AGE": {"type": "integer", "minimum": 0},
                "SESSION_COOKIE_SAMESITE": {"type": "string", "enum": ["Strict", "Lax", "None"]},
                "SESSION_COOKIE_SECURE": {"type": "boolean"},
            },
            is_sensitive=is_sensitive,
        )
    )
```

The widget highlights invalid values as you type. Use your Django form to enforce the same constraints on save.

To keep an existing secret when its input is blank, call `restore_masked_config_values(form.cleaned_data["config"], stored, is_sensitive=is_sensitive)` with the previously saved dictionary. Deleting the row removes the key.

<img src="docs/images/mobile.png" alt="A negative session lifetime highlighted on a phone-sized screen" width="390">
