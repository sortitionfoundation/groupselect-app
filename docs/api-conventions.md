# Engine API conventions

* Wire names: methods and views are `area.verb` (`results.moveParticipant`,
  `participants.page`); the full list with parameters is `schema/api.json`
  (regenerate with `python -m groupselect_engine.schema.dump`; a pytest and a
  vitest keep the committed file honest).
* **Params are snake_case** (Python dataclass fields: `setup_id`,
  `allocation_id`, `field_id`, `file_token`, `n_part_per_group`). **Result
  fields** are camelCase (`nRows`, `rowLabels`, `dataToken`, `statsBlock`,
  `dropTargets`), except the `*_id` keys, which stay snake_case as in the plan.
* A view is a pure `(ctx, params) -> dict`, stamped with `key` and `rev`.
  Every displayed number is formatted in Python.
* Mutating methods return `Mutation {rev, dirty, result, views, invalidated}`;
  the views they declare are rebuilt inline (parameterised ones with the
  params they were last fetched with). Window views (`participants.page`,
  `import.preview`) are never inline.
* Methods that can corrupt state from a stale screen take an optional `rev`;
  a mismatch is a `conflict` error before anything is changed.
* Drag-and-drop rows: `to_row` is an insertion point in the target group as
  shown before the move (`== len(group)` appends).
* Importing is: `importing.upload` -> (`import.preview`,
  `importing.detectHeadings`)* -> `importing.commit`; `importing.release`
  when cancelled.
