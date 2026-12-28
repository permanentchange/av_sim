"""Logical data dependencies only. No vendor SDKs or container semantics."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    name: str
    operation: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    check: str


def validate(inputs: dict[str, str], steps: tuple[Step, ...]) -> None:
    """Reject references before production and ambiguous output ownership."""
    available = set(inputs)
    names = set()
    for step in steps:
        if step.name in names:
            raise ValueError(f"duplicate step: {step.name}")
        names.add(step.name)
        if missing := set(step.inputs) - available:
            raise ValueError(f"{step.name}: unavailable inputs {sorted(missing)}")
        for output in step.outputs:
            if output in available:
                raise ValueError(f"{step.name}: duplicate artifact {output}")
            available.add(output)
