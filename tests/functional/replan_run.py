"""What the API answered while a scenario planned the week again, shared between its steps."""

from dataclasses import dataclass
from typing import Any

from mycoach.job_store import JobStatus


@dataclass
class ReplanRun:
    """What the API answered while the week was planned again.

    Attributes:
        job: The replanning job, once it ended.
        fetch: The fetch job, once it ended.
    """

    job: dict[str, Any] | None = None
    fetch: dict[str, Any] | None = None

    def result(self) -> dict[str, Any]:
        """Return the outcome of a replanning that ran to its end.

        Returns:
            The result of the job.
        """
        assert self.job is not None
        assert self.job["status"] == JobStatus.SUCCEEDED, self.job["failure"]
        result: dict[str, Any] = self.job["result"]
        return result
