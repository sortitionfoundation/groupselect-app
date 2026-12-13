"""Phase 1 goldens reproduced through the RPC views and methods.

What the Qt models showed on screen, and what dropping a participant did.
"""

import pytest

from golden_util import fixture_project, golden


def _grids(loaded):
    g = golden("results_model")
    for setup in loaded.ctx.project.setups:
        for allocation in setup.allocations:
            key = f"{setup.name} / {allocation.name}"
            yield key, setup, allocation, g[key]


def test_results_grid_matches_the_qt_results_model(loaded):
    n = 0
    for key, setup, allocation, expected in _grids(loaded):
        view = loaded.fetch(
            {
                "key": "results.grid",
                "params": {
                    "setup_id": setup.setup_id,
                    "allocation_id": allocation.allocation_id,
                },
            }
        )["results.grid"]
        assert view["cells"] == expected["labels_by_group"], key
        assert [g["statsBlock"] for g in view["groups"]] == expected[
            "per_group_stats_blocks"
        ], key
        assert view["overallBlock"] == expected["overall_stats_block"], key
        assert view["diversityBlock"] == expected["diversity_block"], key
        assert [g["title"] for g in view["groups"]] == expected["headers"][1:]
        assert view["rows"] == expected["row_count_participants"]
        n += 1
    assert n == 6


def test_drop_targets_mirror_the_qt_flags(loaded):
    """Rows of a group: drag+drop; the spare row below it: drop only."""
    DRAG_DROP, DROP_ONLY = 173, 169
    for key, setup, allocation, expected in _grids(loaded):
        view = loaded.fetch(
            {
                "key": "results.grid",
                "params": {
                    "setup_id": setup.setup_id,
                    "allocation_id": allocation.allocation_id,
                },
            }
        )["results.grid"]
        flags = expected["flags_matrix"]
        for target in view["dropTargets"]:
            col = target["group"] + 1
            size = view["groups"][target["group"]]["size"]
            assert target["maxRow"] == size
            assert all(flags[r][col] == DRAG_DROP for r in range(size)), key
            assert flags[size][col] == DROP_ONLY, key
        assert all(flags[r][0] == 0 for r in range(view["rows"]))


def test_tooltip_matches_the_qt_tooltip_role(loaded):
    for key, setup, allocation, expected in _grids(loaded):
        for g, text in enumerate(expected["tooltip_first_row_by_group"]):
            position = allocation.groups[g][0]
            got = loaded.call("participants.tooltip", {"row_position": position})
            assert got["text"] == text, (key, g)


def test_label_falls_back_to_the_row_number_without_a_label_field(loaded):
    project = loaded.ctx.project
    from groupselect_engine.model.field_mode import GSAppFieldMode as M

    project.fields_usage[M.Ignore] += project.fields_usage[M.Label]
    project.fields_usage[M.Label] = []
    setup, allocation = project.setups[0], project.setups[0].allocations[0]
    view = loaded.fetch(
        {
            "key": "results.grid",
            "params": {
                "setup_id": setup.setup_id,
                "allocation_id": allocation.allocation_id,
            },
        }
    )["results.grid"]
    expected = golden("results_model")["__no_label_field__"]
    assert view["cells"][0][: len(expected["first_group_labels"])] == expected[
        "first_group_labels"
    ]


def test_setup_summary_matches_the_qt_summary_model(loaded):
    g = golden("summary_model")
    for setup in loaded.ctx.project.setups:
        view = loaded.fetch(
            {"key": "results.summary", "params": {"setup_id": setup.setup_id}}
        )["results.summary"]
        expected = g[setup.name]
        assert [c["title"] for c in view["columns"]] == expected[
            "horizontal_headers"
        ]
        assert [view["statsRow"], view["metricsRow"]] == expected["cells"]
        assert expected["rowCount"] == 2
        assert expected["columnCount"] == len(view["columns"])
    assert g["__allocation_selected__"] == {"rowCount": 0, "columnCount": 0}


# -- drag and drop --------------------------------------------------------------


def _move(loaded, spec):
    project = loaded.ctx.project
    setup, allocation = project.setups[0], project.setups[0].allocations[0]
    (src_row, src_col), (dst_row, dst_col) = spec["src_row_col"], spec["dst_row_col"]
    before = [list(g) for g in allocation.groups]
    m = loaded.call(
        "results.moveParticipant",
        {
            "setup_id": setup.setup_id,
            "allocation_id": allocation.allocation_id,
            "from_group": src_col - 1,
            "from_row": src_row,
            "to_group": dst_col - 1,
            "to_row": dst_row,
        },
    )
    return before, allocation, m


CROSS_GROUP = [
    "cross_group_insert_in_middle",
    "cross_group_onto_spare_row_appends",
    "cross_group_first_row",
    "via_parent_index",
    "into_shorter_group_spare_row",
]


@pytest.mark.parametrize("case", CROSS_GROUP)
def test_cross_group_moves_reproduce_the_old_app(loaded, case):
    spec = golden("drop_semantics")[case]
    before, allocation, m = _move(loaded, spec)
    changed = {
        str(i): {"before": before[i], "after": allocation.groups[i]}
        for i in range(len(before))
        if before[i] != allocation.groups[i]
    }
    assert changed == spec["changed_groups"]
    assert m["result"]["participant"] == spec["moved_participant_position"]
    # ... and the very same call returned the refreshed grid inline:
    assert m["dirty"] is True and "invalidated" in m


def test_same_group_moves_fix_the_index_shift(loaded):
    """Old: insert at the raw row after deleting -> lands one place late
    when moving down. New: insert *before* the row dropped on."""
    g = golden("drop_semantics")
    down = g["same_group_move_down_middle (BUG: delete-then-insert)"]
    before, allocation, _ = _move(loaded, down)
    old_after = down["changed_groups"]["0"]["after"]
    assert old_after.index(down["moved_participant_position"]) == 3
    new_after = allocation.groups[0]
    moved = down["moved_participant_position"]
    assert new_after.index(moved) == 2  # before row 3 (52), not after it
    assert new_after == [19, 47, moved, 52, 70, 85, 100, 42]

    # moving up and to the spare row were already right:
    for case in ("same_group_move_up", "same_group_to_spare_row"):
        fresh = fixture_project()
        loaded.ctx.projects._project = fresh
        spec = g[case]
        src_col = spec["src_row_col"][1]
        _, allocation, _ = _move(loaded, spec)
        assert allocation.groups[src_col - 1] == spec["changed_groups"][
            str(src_col - 1)
        ]["after"], case


def test_moving_onto_ones_own_position_changes_nothing(loaded):
    project = loaded.ctx.project
    setup, allocation = project.setups[0], project.setups[0].allocations[0]
    before = [list(g) for g in allocation.groups]
    for to_row in (2, 3):  # before itself, and right after itself
        loaded.call(
            "results.moveParticipant",
            {
                "setup_id": setup.setup_id,
                "allocation_id": allocation.allocation_id,
                "from_group": 0, "from_row": 2, "to_group": 0, "to_row": to_row,
            },
        )
        assert allocation.groups == before


@pytest.mark.parametrize(
    "bad",
    [
        {"from_group": 99}, {"to_group": -1}, {"from_row": 8},
        {"to_row": 9}, {"from_row": -1},
    ],
)
def test_out_of_range_moves_are_validation_errors(loaded, bad):
    from base_app.testing.harness import CallError

    project = loaded.ctx.project
    setup, allocation = project.setups[0], project.setups[0].allocations[0]
    params = {
        "setup_id": setup.setup_id, "allocation_id": allocation.allocation_id,
        "from_group": 0, "from_row": 0, "to_group": 1, "to_row": 0, **bad,
    }
    with pytest.raises(CallError) as ei:
        loaded.call("results.moveParticipant", params)
    assert ei.value.kind == "validation"


def test_foreign_ids_are_not_found(loaded):
    from base_app.testing.harness import CallError

    with pytest.raises(CallError) as ei:
        loaded.call(
            "results.moveParticipant",
            {"setup_id": 999, "allocation_id": 1, "from_group": 0, "from_row": 0,
             "to_group": 1, "to_row": 0},
        )
    assert ei.value.kind == "not_found"


def test_export_through_rpc_matches_the_csv_golden(loaded):
    g = golden("exports")
    s1 = loaded.ctx.project.setups[0]
    m = loaded.call(
        "export.run",
        {
            "format": "csv",
            "selection": {"setups": {str(s1.setup_id): "summary_only"}},
        },
    )
    assert m["result"]["bytes"].decode("utf-8") == g["csv_summary_semicolon"]
    assert m["result"]["mime"] == "text/csv"
    assert m["result"]["fileName"].endswith(".csv")
    assert m["views"]["app.status"]["canRepeatExport"] is True
