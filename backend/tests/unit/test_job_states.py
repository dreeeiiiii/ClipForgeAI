import pytest
from app.domain.jobs import (
    TRANSITIONS,
    InvalidTransition,
    JobStatus,
    validate_transition,
)


@pytest.mark.parametrize("current", list(JobStatus))
@pytest.mark.parametrize("target", list(JobStatus))
def test_every_transition(current: JobStatus, target: JobStatus) -> None:
    if target in TRANSITIONS[current]:
        validate_transition(current, target)
    else:
        with pytest.raises(InvalidTransition):
            validate_transition(current, target)
