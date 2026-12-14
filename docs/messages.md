# Editable Message Catalog

Payment and self-payment texts are centralized in one JSON file.

Default source file:

```text
app/messages.json
```

Default runtime file inside the Docker/DSM app container (persistent data mount):

```text
/app/data/messages.json
```

`DRINK_POS_MESSAGES` overrides this path; otherwise the file sits beside the
configured database (`DRINK_POS_DB`).

Historical Raspberry Pi host-path example (not the DSM runtime path):

```text
/home/admin/drink-pos/data/messages.json
```

The app copies the default file to the data folder on startup if it does not
exist. Edit the runtime file to change wording without searching through source
code. Keep the JSON keys unchanged; edit only the values.

Example:

```json
"card_visual_waiting_title": "Warten auf Kartenterminal"
```

Placeholders like `{provider}`, `{payment_label}`, `{total}`, and `{open_items}`
are replaced by the app.
