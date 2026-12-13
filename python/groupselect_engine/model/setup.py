"""A named ensemble of allocations, as shown in the Results tab."""

from dataclasses import dataclass, field
from typing import Any

from groupselect import AllocationEnsemble
from groupselect.allocation import Allocation, ParticipantGroup

from base_app.errors import NotFoundError


def next_unique_name(prefix: str, existing_names: list[str]) -> str:
    """Return "<prefix> <n>", n starting at len(existing_names) + 1.

    If that name is already taken, n is bumped until a free one is found.
    """
    n = len(existing_names) + 1
    while f"{prefix} {n}" in existing_names:
        n += 1
    return f"{prefix} {n}"


@dataclass
class GSAllocation:
    """One round: a stable id, a name and its groups.

    ``groups[g]`` lists the participants of group ``g`` as 0-based row
    *positions* in the participants' data (what groupselect works with),
    in display order.
    """

    allocation_id: int
    name: str
    groups: list[list[int]]

    def as_allocation(self) -> Allocation:
        """Return it as a groupselect `Allocation` (copy)."""
        return Allocation(ParticipantGroup(g) for g in self.groups)


@dataclass
class GSSetup:
    """One "Setup": a named list of allocations, each with a stable id.

    Name, id and groups live in one record per allocation, so deleting one
    can never leave the parallel lists of the old app out of step.
    """

    name: str
    setup_id: int
    allocations: list[GSAllocation] = field(default_factory=list)

    @property
    def ensemble(self) -> AllocationEnsemble:
        """The allocations as a groupselect ensemble (a fresh copy)."""
        return AllocationEnsemble(a.as_allocation() for a in self.allocations)

    @property
    def allocation_names(self) -> list[str]:
        """The allocations' names, in order."""
        return [a.name for a in self.allocations]

    @property
    def allocation_ids(self) -> list[int]:
        """The allocations' ids, in order."""
        return [a.allocation_id for a in self.allocations]

    def next_allocation_name(self) -> str:
        """Return the next default "Round #" name, unique in the setup."""
        return next_unique_name("Round", self.allocation_names)

    def add_allocations(self, new_allocations: Any, next_id) -> None:
        """Append allocations (each a list of groups), named and numbered.

        `next_id` is called once per allocation for its stable id.
        """
        for allocation in new_allocations:
            self.allocations.append(
                GSAllocation(
                    allocation_id=next_id(),
                    name=self.next_allocation_name(),
                    groups=[[int(p) for p in g] for g in allocation],
                )
            )

    def index_of(self, allocation_id: int) -> int:
        """Return the position of an allocation; `NotFoundError` if gone."""
        for i, a in enumerate(self.allocations):
            if a.allocation_id == allocation_id:
                return i
        raise NotFoundError(f"There is no round with id {allocation_id}.")

    def get(self, allocation_id: int) -> GSAllocation:
        """Return an allocation by id; `NotFoundError` if it is gone."""
        return self.allocations[self.index_of(allocation_id)]

    # -- file format: parallel lists, as specified for the project file ----

    def to_dict(self) -> dict[str, Any]:
        """Return plain data (see the project file format)."""
        return {
            "name": self.name,
            "setup_id": self.setup_id,
            "allocation_names": self.allocation_names,
            "allocation_ids": self.allocation_ids,
            "ensemble": [
                [list(g) for g in a.groups] for a in self.allocations
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GSSetup":
        """Rebuild from `to_dict()` data, checking the lists line up."""
        names = data["allocation_names"]
        ids = data["allocation_ids"]
        ensemble = data["ensemble"]
        if not len(names) == len(ids) == len(ensemble):
            raise ValueError(
                "allocation names, ids and ensemble differ in length"
            )
        return cls(
            name=data["name"],
            setup_id=data["setup_id"],
            allocations=[
                GSAllocation(
                    allocation_id=int(i),
                    name=str(n),
                    groups=[[int(p) for p in g] for g in groups],
                )
                for n, i, groups in zip(names, ids, ensemble)
            ],
        )
