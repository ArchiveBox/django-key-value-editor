"""### `django_key_value_editor/plugin_config_grid.html`

Include the [settings panels](django_key_value_editor/templates/django_key_value_editor/plugin_config_grid.html) inside a form.
Pass `plugin_groups` with a `field_name` and a `plugins` list per group. Each panel needs a `name`, `label` and
`config_fields` built with [`config_field`](#config_field). Set `selected` on the first panel to display.

Load the [panel assets](tests/test_widgets.py#L141) for tabs, search and units. The browser updates the form controls
as people edit. Your view validates and saves the submitted values.

### `plugins/config_field.html`

Extend the [field template](django_key_value_editor/templates/plugins/config_field.html) to customize `label`, `widget` or `help`.
Override the panel's `fields` block to choose a different template for individual settings.

### `plugins/config_editor.html`

Use the [text editor](django_key_value_editor/templates/plugins/config_editor.html) for multiline settings.
It replaces the `widget` block with a text area and keeps the field’s label and help text.
"""
