# Project file format (`.gspr`, schema version 2)

A gzip-compressed (deterministic: no timestamp) JSON envelope:

```json
{"format": "base-app-project", "app_id": "GroupSelect",
 "app_version": "3.0.0", "schema_version": 2, "data": { ... }}
```

Schema version 1 was the desktop app's jsonpickle format. There is **no
reader** for it; opening one gives a friendly `ProjectMigrationError`.

```python
{
  "source": {                       # null until data is imported
    "kind": "file" | "example",
    "column_naming": {"0": "Name", "1": null},   # column id -> name
    "data": {"index": [1, 2, ...], "columns": [0, 1], "values": [["Ann", "34"], ...]},
    # kind == "file":    "filename", "file_type": "xls"|"csv", "config": FileConfig
    # kind == "example": "example": {"type": "predefined", "name": "default.csv"}
    #                              | {"type": "synthetic", "n": 40}
  },
  "terms": {"2": [["Male", "Man"], ["Female", "Woman"]]},
  "fields_usage": {"Ignore": [...], "Keep": [...], "Label": [...],
                   "Diversify": [...], "Cluster": [...]},   # enum by NAME
  "manuals": {"7": 0},              # participant row LABEL (1-based) -> group (0-based)
  "settings": {"n_part_per_group": 8, ..., "pareto_probs": {"3": 0.5}},
  "setups": [{"name": "Setup 1", "setup_id": 7,
              "allocation_names": ["Round 1"], "allocation_ids": [8],
              "ensemble": [[[0, 3, 7], [1, 2]]]}],      # positions, per round, per group
  "selected_setup": 7, "selected_allocation": null,     # ids, or null
  "export_settings": {"format": "xlsx", "csv_sep": ";", "csv_quote": "\"",
                      "selection": {...}} | null,        # no file path
  "next_id": 9
}
```

* **Int keys.** Every `dict[int, X]` (`column_naming`, `terms`, `manuals`,
  `settings.pareto_probs`, `export_settings.selection.setups`) goes through
  `base_app.project.keys` (strict, explicit). A property test round-trips
  random projects through real JSON.
* **Parsed values, not file bytes.** All cells are strings (missing = `""`).
  Original bytes live in the worker for the session only, so "Update import"
  asks for the file again.
* The loader rejects inconsistent files (unknown columns, positions outside
  the data, mismatched lists, invalid settings) with a user-facing message.
