"""Loads the sample cases into an empty database."""

from pathlib import Path

from app.contracts.models import OnboardingCase
from app.db.repository import Repository

SAMPLES_DIR = Path(__file__).resolve().parents[3] / "samples"


def load_samples(directory: Path = SAMPLES_DIR) -> list[OnboardingCase]:
    return [
        OnboardingCase.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.json"))
    ]


def seed_if_empty(repository: Repository) -> int:
    """Insert the samples if there are no cases. Return how many were added."""
    if repository.has_cases():
        return 0
    return sum(repository.create_case(case) for case in load_samples())
