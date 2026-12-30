# django-key-value-widget

Edit JSON objects in Django forms with autocomplete, type hints and write-only values. Each row represents one key and value.

![A Django session settings form with typed fields and a masked secret key](docs/images/settings.png)

```sh
uv add git+https://github.com/ArchiveBox/django-key-value-widget.git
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
