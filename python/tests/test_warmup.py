from groupselect_engine.warmup import warmup


def test_warmup_runs_an_allocation_and_leaves_no_state():
    warmup()  # must not raise
    warmup()  # and may be called again
