"""Boot-time warm-up: pay the import costs inside the loading bar.

``import pandas`` alone takes a second or two under Pyodide, and the first
``allocate_pandas`` call imports numpy-heavy parts of groupselect on top of
that. Running a throwaway allocation on a tiny frame at boot moves all of it
out of the user's first click and into a progress bar they are already
watching.
"""

import pandas as pd
from groupselect import Algorithm, FieldMode, allocate_pandas


def warmup() -> None:
    """Import everything an allocation needs and run a 12-row example."""
    frame = pd.DataFrame(
        {
            0: [f"Person {i}" for i in range(12)],
            1: ["A", "B", "C"] * 4,
            2: ["x", "y"] * 6,
        }
    ).astype(str)
    allocate_pandas(
        participants=frame,
        fields={
            0: FieldMode.Ignore,
            1: FieldMode.Diversify,
            2: FieldMode.Diversify,
        },
        n_part_per_group=[4],
        settings={"seed": 0, "pareto_probs": {1: 0.5, 2: 0.5}},
        return_full=True,
        algorithm=Algorithm.HERMES,
    )
