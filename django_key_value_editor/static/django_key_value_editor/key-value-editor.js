document.querySelectorAll('.key-value-editor').forEach(editor => {
    const hidden = editor.querySelector('input[type="hidden"][name]');
    const widgetId = hidden.id;
    const configMeta = JSON.parse(editor.querySelector('script[type="application/json"]').textContent);
    var rowCounter = editor.querySelectorAll('.key-value-row').length;

    function stringifyValue(value) {
        return typeof value === 'string' ? value : JSON.stringify(value);
    }

    function getTypes(meta) {
        if (!meta || meta.type === undefined || meta.type === null) {
            return [];
        }
        return Array.isArray(meta.type) ? meta.type : [meta.type];
    }

    function getMetaForKey(key) {
        if (!key) {
            return null;
        }

        let meta = Object.hasOwn(configMeta, key) ? configMeta[key] : null;
        if (meta?.anyOf) {
            const types = meta.anyOf.flatMap(getTypes);
            const concrete = meta.anyOf.filter(option => option.type !== 'null');
            meta = {...(concrete.length === 1 ? concrete[0] : {}), ...meta, type: types};
        }
        return editor.getMetaForKey ? editor.getMetaForKey(key, meta) : meta;
    }

    function describeMeta(meta) {
        if (!meta) {
            return '';
        }

        var details = '';
        if (Array.isArray(meta.enum) && meta.enum.length) {
            details = 'Allowed: ' + meta.enum.map(stringifyValue).join(', ');
        } else {
            var types = getTypes(meta);
            if (types.length) {
                details = 'Expected: ' + types.join(' or ');
            }
        }

        if (meta.minimum !== undefined || meta.maximum !== undefined) {
            var bounds = [];
            if (meta.minimum !== undefined) bounds.push('min ' + meta.minimum);
            if (meta.maximum !== undefined) bounds.push('max ' + meta.maximum);
            details += (details ? ' ' : '') + '(' + bounds.join(', ') + ')';
        }

        return [meta.description || '', details].filter(Boolean).join(' ');
    }

    function getExampleInput(meta) {
        var types = getTypes(meta);
        if (types.includes('array')) {
            return 'Example: ["value"]';
        }
        if (types.includes('object')) {
            return 'Example: {"key": "value"}';
        }
        return '';
    }

    function parseValue(raw) {
        try {
            if (raw === 'true') return true;
            if (raw === 'false') return false;
            if (raw === 'null') return null;
            if (raw !== '' && !isNaN(raw)) return Number(raw);
            if ((raw.startsWith('{') && raw.endsWith('}')) ||
                (raw.startsWith('[') && raw.endsWith(']')) ||
                (raw.startsWith('"') && raw.endsWith('"'))) {
                return JSON.parse(raw);
            }
        } catch (error) {
            return raw;
        }
        return raw;
    }

    function sameValue(left, right) {
        return left === right || JSON.stringify(left) === JSON.stringify(right);
    }

    function parseTypedValue(raw, typeName, meta) {
        const validation = meta?.validate?.(raw, typeName);
        if (validation) return validation;
        var numberValue;
        var parsed;

        if (typeName === 'string') {
            if (meta.pattern) {
                try {
                    if (!(new RegExp(meta.pattern)).test(raw)) {
                        return { ok: false, value: raw, message: 'Must match pattern ' + meta.pattern };
                    }
                } catch (error) {}
            }
            return { ok: true, value: raw, message: '' };
        }

        if (typeName === 'integer') {
            if (!/^-?\d+$/.test(raw)) {
                return { ok: false, value: raw, message: 'Must be an integer' };
            }
            numberValue = Number(raw);
            if (meta.minimum !== undefined && numberValue < meta.minimum) {
                return { ok: false, value: numberValue, message: 'Must be at least ' + meta.minimum };
            }
            if (meta.maximum !== undefined && numberValue > meta.maximum) {
                return { ok: false, value: numberValue, message: 'Must be at most ' + meta.maximum };
            }
            return { ok: true, value: numberValue, message: '' };
        }

        if (typeName === 'number') {
            if (raw === '' || isNaN(raw)) {
                return { ok: false, value: raw, message: 'Must be a number' };
            }
            numberValue = Number(raw);
            if (meta.minimum !== undefined && numberValue < meta.minimum) {
                return { ok: false, value: numberValue, message: 'Must be at least ' + meta.minimum };
            }
            if (meta.maximum !== undefined && numberValue > meta.maximum) {
                return { ok: false, value: numberValue, message: 'Must be at most ' + meta.maximum };
            }
            return { ok: true, value: numberValue, message: '' };
        }

        if (typeName === 'boolean') {
            var lowered = raw.toLowerCase();
            if (lowered === 'true' || raw === '1') return { ok: true, value: true, message: '' };
            if (lowered === 'false' || raw === '0') return { ok: true, value: false, message: '' };
            return { ok: false, value: raw, message: 'Must be true or false' };
        }

        if (typeName === 'null') {
            return raw === 'null'
                ? { ok: true, value: null, message: '' }
                : { ok: false, value: raw, message: 'Must be null' };
        }

        if (typeName === 'array' || typeName === 'object') {
            try {
                parsed = JSON.parse(raw);
            } catch (error) {
                return { ok: false, value: raw, message: 'Must be valid JSON' };
            }

            if (typeName === 'array' && Array.isArray(parsed)) {
                return { ok: true, value: parsed, message: '' };
            }
            if (typeName === 'object' && parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
                return { ok: true, value: parsed, message: '' };
            }

            return {
                ok: false,
                value: parsed,
                message: typeName === 'array' ? 'Must be a JSON array' : 'Must be a JSON object',
            };
        }

        return { ok: true, value: parseValue(raw), message: '' };
    }

    function validateValueAgainstMeta(raw, meta) {
        if (!meta || raw === '') {
            return { state: 'neutral', value: raw, message: '' };
        }

        var enumValues = Array.isArray(meta.enum) ? meta.enum : [];
        var types = getTypes(meta);
        if (!types.length) {
            types = ['string'];
        }

        var error = 'Invalid value';
        for (var i = 0; i < types.length; i++) {
            var candidate = parseTypedValue(raw, types[i], meta);
            if (!candidate.ok) {
                error = candidate.message || error;
                continue;
            }
            if (enumValues.length && !enumValues.some(function(enumValue) {
                return sameValue(enumValue, candidate.value) || stringifyValue(enumValue) === raw;
            })) {
                error = 'Must be one of: ' + enumValues.map(stringifyValue).join(', ');
                continue;
            }
            return { state: 'valid', value: candidate.value, message: '' };
        }

        return { state: 'invalid', value: raw, message: error };
    }

    function ensureRowId(row) {
        if (!row.dataset.rowId) {
            row.dataset.rowId = String(rowCounter++);
        }
        return row.dataset.rowId;
    }

    function readKey(input) {
        // Spaces can be significant in a stored JSON property name.
        return input.value === input.defaultValue ? input.value : input.value.trim();
    }

    function readValue(input) {
        if (input.type === 'checkbox') return String(input.checked);
        if (input.multiple) {
            return JSON.stringify(Array.from(input.selectedOptions, option => JSON.parse(option.dataset.json)));
        }
        return input.value;
    }

    function setRowHelp(row, meta) {
        const help = row.querySelector('.kv-help');
        help.replaceChildren();
        if (!meta) return;
        if (meta.extra) help.append(meta.extra);
        if (meta.writeOnly) return;
        if (meta.example) help.append(meta.example);
        if (/^(https?:\/\/|\/(?![\/\\]))/i.test(meta.docs_url)) {
            const link = document.createElement('a');
            link.href = meta.docs_url;
            link.rel = 'noopener';
            link.target = '_blank';
            link.textContent = 'Documentation';
            help.append(link);
        }
    }

    function showKey(row) {
        const keyInput = row.querySelector('.kv-key');
        const key = readKey(keyInput);
        const known = Object.hasOwn(configMeta, key);
        // Keep typing possible when a short key is also a prefix of a longer key.
        // Commit the selection when the user leaves the key picker.
        if (known && keyInput !== document.activeElement) {
            keyInput.type = 'hidden';
            keyInput.value = key;
        }
        const label = row.querySelector(':scope > label');
        label.hidden = keyInput.type !== 'hidden';
        row.querySelector('details').hidden = !known;
    }

    function configureValueInput(row, raw) {
        const keyInput = row.querySelector('.kv-key');
        const key = readKey(keyInput);
        const meta = getMetaForKey(key);
        const controls = row.querySelector('.kv-control');
        const previous = controls.querySelector('.kv-value');
        const saved = previous.dataset.hadValue && keyInput.defaultValue === key;
        const sensitive = meta?.writeOnly || (previous.dataset.sensitive && keyInput.defaultValue === key);
        // A renamed password field must never reveal its typed value as ordinary text.
        if (raw === undefined) raw = previous.type === 'password' && !sensitive ? '' : readValue(previous);
        const types = getTypes(meta);
        const multiple = types.includes('array');
        const choices = multiple ? meta.items?.enum : meta?.enum;
        const label = meta?.title || key || 'Value';
        const example = meta?.examples?.[0] ?? meta?.default;
        const input = document.createElement(sensitive ? 'input' : choices?.length ? 'select' :
            multiple || types.includes('object') || raw.includes('\n') ? 'textarea' : 'input');
        input.className = 'kv-value';
        input.id = widgetId + '_value_' + ensureRowId(row);
        input.setAttribute('aria-label', label);
        // Reuse the field template, including its disclosure and label, for live additions.
        const title = row.querySelector(':scope > label');
        title.htmlFor = input.id;
        title.firstElementChild.title = key;
        title.firstElementChild.textContent = label;
        const help = row.querySelector('.plugin-config-help');
        help.id = 'help_' + input.id;
        help.firstElementChild.textContent = meta?.description || (meta && !meta.title ? describeMeta(meta) : '');
        const details = row.querySelector('details');
        details.querySelector(':scope > code').textContent = key;
        details.querySelector('.plugin-config-current code').textContent =
            !sensitive && keyInput.defaultValue === key && raw ? stringifyValue(coerceValueForStorage(key, raw)) : '—';
        details.querySelector('.plugin-config-default > code').textContent =
            !sensitive && meta?.default !== undefined ? stringifyValue(meta.default) || '""' : '—';
        showKey(row);
        controls.replaceChildren(input);
        setRowHelp(row, meta);
        input.setAttribute('aria-describedby', help.id);
        keyInput.setCustomValidity(editor.hasAttribute('data-closed') && key && !Object.hasOwn(configMeta, key) ? 'Choose a listed key' : '');
        if (sensitive) {
            input.type = 'password';
            input.autocomplete = 'off';
            input.dataset.sensitive = '1';
            if (saved) input.dataset.hadValue = '1';
            input.placeholder = saved ? 'Leave blank to keep current value' : 'Value';
            input.value = raw;
        } else if (choices?.length) {
            input.multiple = multiple;
            const parsed = multiple ? parseValue(raw) : raw;
            const selected = Array.isArray(parsed) ? parsed.map(stringifyValue) : [raw];
            // Old choices can disappear from a schema. Keep them visible until
            // the user explicitly chooses a replacement.
            for (const value of [...choices, ...selected.filter(v => v && !choices.some(c => stringifyValue(c) === v))]) {
                const text = stringifyValue(value);
                const option = new Option(text, text, false, selected.includes(text));
                option.dataset.json = JSON.stringify(value);
                input.add(option);
            }
            if (!multiple) input.value = raw;
            else input.size = Math.min(5, input.options.length);
        } else if (types.includes('boolean') && !types.includes('string') && /^(true|false|1|0)?$/i.test(raw)) {
            input.type = 'checkbox';
            input.setAttribute('role', 'switch');
            input.checked = /^(true|1)$/i.test(raw);
        } else {
            input.placeholder = example !== undefined ? stringifyValue(example) : getExampleInput(meta) || 'Value';
            if (input.tagName === 'TEXTAREA') {
                input.rows = Math.max(2, Math.min(10, raw.split('\n').length));
                input.spellcheck = false;
            } else if ((types.includes('integer') || types.includes('number')) && !types.includes('string') &&
                       (!raw || (Number.isFinite(Number(raw)) && !/\s/.test(raw)))) {
                input.type = 'number';
                const step = meta.multipleOf || (types.includes('integer') ? 1 : 'any');
                input.step = step;
                if (meta.minimum != null) input.min = meta.minimum;
                if (meta.maximum != null) input.max = meta.maximum;
                if (['ms','s','B'].includes(meta.unit)) {
                    input.dataset.quantityKind = meta.unit === 'B' ? 'bytes' : 'duration';
                    input.dataset.baseUnit = meta.unit;
                    input.dataset.quantityInteger = String(step !== 'any');
                    input.dataset.quantitySlider = 'true';
                }
            }
            input.value = raw;
        }
        enhanceNumber(input);
    }

    function enhanceNumber(input) {
        if (input.dataset.quantityKind) {
            window.refreshQuantities(input);
        } else if (input.type === 'number' && input.min && input.max && Number(input.max) > Number(input.min)) {
            const slider = document.createElement('input');
            slider.type = 'range';
            slider.min = input.min;
            slider.max = input.max;
            slider.step = input.step;
            slider.value = input.value || input.min;
            slider.setAttribute('aria-label', input.getAttribute('aria-label') + ' slider');
            input.before(slider);
            slider.addEventListener('input', () => {
                input.value = slider.value;
                input.dispatchEvent(new Event('input', {bubbles: true}));
            });
            input.addEventListener('input', () => { slider.value = input.value; });
        }
    }

    function setValueValidationState(input, state, message) {
        input.setAttribute('aria-invalid', String(state === 'invalid'));
        input.title = message || '';
        const help = input.closest('.key-value-row').querySelector('.kv-help');
        help.querySelector('[role=alert]')?.remove();
        if (message) {
            const error = document.createElement('span');
            error.setAttribute('role', 'alert');
            error.textContent = message;
            help.append(error);
        }
    }

    function applyValueValidation(row) {
        const key = readKey(row.querySelector('.kv-key'));
        const input = row.querySelector('.kv-value');
        const validation = validateValueAgainstMeta(readValue(input), getMetaForKey(key));
        setValueValidationState(input, validation.state, validation.message);
    }

    function coerceValueForStorage(key, raw) {
        const meta = getMetaForKey(key);
        if (!meta) return parseValue(raw);
        const validation = validateValueAgainstMeta(raw, meta);
        return validation.state === 'valid' ? validation.value : raw;
    }

    function initializeRows() {
        editor.querySelectorAll('.key-value-row').forEach(row => {
            const input = row.querySelector('.kv-value');
            const key = readKey(row.querySelector('.kv-key'));
            const meta = getMetaForKey(key);
            const label = row.querySelector(':scope > label');
            input.setAttribute('aria-label', label.textContent.trim());
            setRowHelp(row, meta);
            input.setAttribute('aria-describedby', row.querySelector('.plugin-config-help').id);
            enhanceNumber(input);
            applyValueValidation(row);
        });
    }

    function updateHiddenField() {
        const result = [];
        for (const row of editor.querySelectorAll('.key-value-row')) {
            const key = readKey(row.querySelector('.kv-key'));
            if (!key) continue;
            // Keep untouched JSON byte-exact, including integers outside JS's
            // safe range, leading zeroes, whitespace and multi-line strings.
            const original = row.getAttribute('data-original-json');
            const value = readValue(row.querySelector('.kv-value'));
            const json = original ?? JSON.stringify(coerceValueForStorage(key, value));
            result.push(JSON.stringify(key) + ':' + json);
        }
        hidden.value = '{' + result.join(',') + '}';
    }

    // Clone the blank Django row, so dynamically added keys use exactly the
    // same markup and escaping as the rows received from the server.
    const blank = editor.querySelector('template').content.firstElementChild;
    function addKeyValueRow(key, raw) {
        const row = blank.cloneNode(true);
        const keyInput = row.querySelector('.kv-key');
        if (key !== undefined) {
            keyInput.defaultValue = key;
        }
        editor.querySelector('.key-value-rows').append(row);
        configureValueInput(row, raw);
        // Only a row opened with Add row can always be discarded. Values
        // loaded later by the form use the same policy as server-rendered rows.
        if (key !== undefined && !editor.hasAttribute('data-can-remove')) {
            row.querySelector('[data-remove-config-row]').remove();
        }
        if (key === undefined) keyInput.focus();
        return row;
    }

    function removeKeyValueRow(btn) {
        var row = btn.closest('.key-value-row');
        row.remove();
        updateHiddenField();
    }

    function configRowForKey(key, create = true) {
        const row = Array.from(editor.querySelectorAll('.key-value-row')).find(row => readKey(row.querySelector('.kv-key')) === key);
        if (row || !create) return row;
        return addKeyValueRow(key);
    }

    editor.setConfigRow = (key, value) => {
        const row = configRowForKey(key, Boolean(value));
        if (!row) return;
        const input = row.querySelector('.kv-value');
        // Initial synchronization must preserve an explicitly empty saved
        // value. Only remove the row when clearing a previous value.
        if (!value) {
            if (input.value) removeKeyValueRow(input);
            return;
        }
        // A linked field can emit both input and change for the same edit.
        // Avoid rebuilding the form and overwriting unedited JSON on the latter.
        if (input.value === value) return;
        input.value = value;
        input.dispatchEvent(new Event('input', { bubbles: true }));
    };

    // A host can load another record without knowing which controls represent
    // its values. Preserve JSON types even for arbitrary keys and empty arrays.
    editor.replaceValues = values => {
        editor.querySelector('.key-value-rows').replaceChildren();
        for (const [key, value] of Object.entries(values)) {
            // A stored write-only value should never populate a new password input.
            const raw = getMetaForKey(key)?.writeOnly ? '' : stringifyValue(value);
            const row = addKeyValueRow(key, raw);
            if (row.querySelector('.kv-value').type !== 'password') {
                row.dataset.originalJson = JSON.stringify(value);
            }
            applyValueValidation(row);
        }
        updateHiddenField();
    };

    function prefillConfigFromQuery() {
        var params = new URLSearchParams(window.location.search);
        var consumedConfigKeys = [];
        params.forEach(function(value, key) {
            if (!/^[A-Z][A-Z0-9_]*$/.test(key) || !Object.hasOwn(configMeta, key)) {
                return;
            }
            consumedConfigKeys.push(key);
            var match = configRowForKey(key);
            var valueInput = match && match.querySelector('.kv-value');
            if (valueInput) {
                configureValueInput(match, value);
                match.removeAttribute('data-original-json');
                applyValueValidation(match);
            }
        });
        updateHiddenField();
        if (consumedConfigKeys.length) {
            var cleanUrl = new URL(window.location.href);
            consumedConfigKeys.forEach(function(key) { cleanUrl.searchParams.delete(key); });
            window.history.replaceState(null, '', cleanUrl.pathname + cleanUrl.search + cleanUrl.hash);
        }
    }

    function focusConfigKeyFromHash() {
        // Deep-link affordance: ``…/change/#SOME_KEY`` jumps directly
        // to (or creates) the matching row in this editor.
        var hash = (window.location.hash || '').replace(/^#/, '').trim();
        if (!hash || !/^[A-Z][A-Z0-9_]*$/.test(hash)) {
            return;
        }
        var match = configRowForKey(hash);
        if (!match) {
            return;
        }
        match.scrollIntoView({ behavior: 'smooth', block: 'center' });
        var prevOutline = match.style.outline;
        match.style.outline = '2px solid light-dark(#f59e0b, #edd195)';
        match.style.outlineOffset = '2px';
        match.style.transition = 'outline 1.2s ease-out';
        setTimeout(function() {
            match.style.outline = prevOutline || 'none';
        }, 1400);
        var valueInput = match.querySelector('.kv-value');
        if (valueInput) {
            valueInput.focus();
            try { valueInput.setSelectionRange(valueInput.value.length, valueInput.value.length); } catch (e) {}
        }
    }

    editor.addEventListener('click', event => {
        const remove = event.target.closest('[data-remove-config-row]');
        if (remove) removeKeyValueRow(remove);
        if (event.target.closest('[data-add-config-row]')) addKeyValueRow();
    });

    // Native autocomplete needs its options only when someone edits a key.
    // The same datalist is already in the document when scripting is disabled.
    if (editor.querySelector('noscript')) editor.addEventListener('focusin', function loadOptions(event) {
        if (!event.target.matches('.kv-key')) return;
        const source = editor.querySelector('noscript');
        source.insertAdjacentHTML('afterend', source.textContent);
        source.remove();
        editor.removeEventListener('focusin', loadOptions);
    });

    if (editor.prefillFromURL) window.addEventListener('hashchange', focusConfigKeyFromHash);

    // Update on any input change
    var rowsEl = editor.querySelector('.key-value-rows');

    rowsEl.addEventListener('focusout', event => {
        if (event.target.matches('.kv-key')) showKey(event.target.closest('.key-value-row'));
    });

    rowsEl.addEventListener('input', function(event) {
        var row = event.target.closest('.key-value-row');
        if (!row) {
            return;
        }

        if (event.target.classList.contains('kv-key')) {
            configureValueInput(row);
        }

        if (event.target.classList.contains('kv-key') || event.target.classList.contains('kv-value')) {
            // Renaming a custom key does not convert its original JSON value.
            if (event.target.classList.contains('kv-value') || Object.hasOwn(configMeta, readKey(event.target))) {
                row.removeAttribute('data-original-json');
            }
            applyValueValidation(row);
            updateHiddenField();
        }
    });

    // Let other deferred widgets read the query before consuming its parameters.
    document.addEventListener('DOMContentLoaded', () => {
        initializeRows();
        if (editor.prefillFromURL) {
            prefillConfigFromQuery();
            focusConfigKeyFromHash();
        }
        updateHiddenField();
    }, {once: true});
});
