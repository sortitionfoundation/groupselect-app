# Golden files — characterisation of the Qt app

Produced by `generate_goldens.py` from `groupselect-app` commit
`1123148d6f84a95c70097f117bce3e36cfd826cb` (Qt/PySide6 app, `main`) with
`groupselect-lib` v0.4.0. Every later phase must reproduce these
byte-for-byte, except where a fix listed in the plan changes behaviour
(then update the golden in the same commit and say why).

Regenerate / verify (needs the read-only reference worktree `../groupselect-app-ref`
synced with `uv sync --python 3.11`):

    cd ../groupselect-app-ref
    QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 \
      uv run python ../groupselect-app/tests/golden/generate_goldens.py [--check]

`fixture.json` holds the *inputs*, including the stored output of
`allocate_pandas`, so the goldens don't depend on re-running the algorithm.

| File | Pins |
|---|---|
| `dataframes.json` | raw / mapped / terminology frames; the NaN-on-unlisted-term quirk |
| `allocation_frames.json`, `setup_summaries.json` | `build_allocation_dataframe`, `build_setup_summary_dataframe` |
| `components.json` | `resolve_components` over every scope; sheet-name sanitising |
| `stats_blocks.json` | `_field_stats_lines` vs `GSSetupSummaryTableModel._combined_block`, percent + plain |
| `results_model.json` | `GSResultsTableModel`: labels, per-group (zero-count reindexed) / overall / diversity blocks, `flags()` |
| `summary_model.json` | `GSSetupSummaryTableModel` cells and headers |
| `drop_semantics.json` | `dropMimeData` — the contract for `results.moveParticipant` |
| `naming.json` | `next_unique_name`, `excel_col_name`, id sequence |
| `manuals_contract.json` | `allocate_pandas` `manuals`: keys are 0-based **positions**; Legacy/DREAM/HERMES behaviour |
| `exports.json` | CSV bytes and XLSX content of `export_to_file` |
| `example_data.json` | example-data feature shapes |
| `settings.json` | `settings_template`, `ALGORITHM_SETTINGS`, sep/quote options |

## Findings worth knowing

* `manuals` keys: the UI stores 1-based index **labels**; `allocate_pandas`
  validates **positions** (`0 <= k < n`). A manual on the last participant
  therefore raises, and every other manual pins the *next* participant.
* groupselect-lib v0.4.0 (not modified): DREAM and HERMES raise `TypeError` for
  any non-empty `manuals`; Legacy applies manuals in shuffled coordinates, so the
  requested group is not honoured. Manual assignment is effectively broken in
  the library; record for the upstream review.
