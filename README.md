# django-key-value-widget

[![Tests](https://github.com/ArchiveBox/django-key-value-widget/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-key-value-widget/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🗝️ Edit a Django JSONField one row at a time. JSON Schema properties turn into switches, selects, multiselects, sliders and masked inputs. You can also type your own keys.

![A Django session settings form with typed fields and a masked secret key](docs/images/settings.png)

```sh
uv add git+https://github.com/ArchiveBox/django-key-value-widget.git
```

```mermaid
flowchart LR
    A["Stored JSON"] --> B["Editable rows"]
    C["JSON Schema"] --> B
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
            schema={
                "type": "object",
                "properties": {
                    "SESSION_COOKIE_AGE": {"type": "integer", "minimum": 0, "maximum": 2592000},
                    "SESSION_COOKIE_SAMESITE": {"type": "string", "enum": ["Strict", "Lax", "None"]},
                    "SESSION_COOKIE_SECURE": {"type": "boolean", "default": False},
                    "LANGUAGES_BIDI": {"type": "array", "items": {"enum": ["ar", "fa", "he", "ur"]}},
                    "SECRET_KEY": {"type": "string", "writeOnly": True},
                },
            },
        )
    )
```

Use `title`, `description`, `examples`, `default` and `docs_url` for inline help. Numeric properties with `unit` set to `s`, `ms` or `B` let users change display units while keeping the stored unit. Set `additionalProperties` to `False` to limit the editor to known keys. Enforce constraints in your Django form on save.

To keep an existing secret when its input is blank, call `restore_masked_config_values(form.cleaned_data["config"], stored, is_sensitive=is_sensitive)` with the previously saved dictionary. Deleting the row removes the key.

<img src="docs/images/mobile.png" alt="A negative session lifetime highlighted on a phone-sized screen" width="390">
