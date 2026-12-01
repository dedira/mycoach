"""Routes of the jobs on weeks: propose next week, or plan the rest of this one again.

Both ask the reasoning model, which may work for minutes; each answers at once with its
job, which the client polls. Asked again while one is pending, each answers that one.
"""

import uuid

from fastapi import Request

from mycoach.api.jobs import (
    START_ERRORS,
    JobAnswer,
    JobRoutes,
    common_fields,
    runner_of,
)
from mycoach.application.jobs import (
    JobKind,
    TypedJob,
    job_of,
    latest_job_of,
    start_week_proposal,
    start_week_replan,
)
from mycoach.application.plans import WeekProposal
from mycoach.application.replanning import WeekReplan


class WeekProposalJobAnswer(JobAnswer):
    """A job proposing next week.

    Attributes:
        result: The proposal and the week stored, once it succeeded; a week may still
            be refused when an input changed meanwhile, as `result.refused` says.
    """

    result: WeekProposal | None


class WeekReplanJobAnswer(JobAnswer):
    """A job planning the rest of this week again.

    Attributes:
        result: The new version stored and the days it changed, once it succeeded; it
            may still be refused when an input changed meanwhile, as `result.refused`
            says.
    """

    result: WeekReplan | None


def start_next_week_proposal(request: Request) -> WeekProposalJobAnswer:
    """Ask for next week; the model may work for minutes.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job, or the one already queued or running.
    """
    return _week_proposal(start_week_proposal(runner_of(request)))


def read_latest_week_proposal(request: Request) -> WeekProposalJobAnswer:
    """Read the week proposal asked for last, to resume a screen closed meanwhile.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _week_proposal(latest_job_of(runner_of(request), JobKind.WEEK_PROPOSAL, WeekProposal))


def read_week_proposal(job_id: uuid.UUID, request: Request) -> WeekProposalJobAnswer:
    """Poll a job proposing next week.

    Args:
        job_id: The job's identifier.
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    job = job_of(runner_of(request), JobKind.WEEK_PROPOSAL, str(job_id), WeekProposal)
    return _week_proposal(job)


def start_this_week_replan(request: Request) -> WeekReplanJobAnswer:
    """Ask for the rest of this week again; the model may work for minutes.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job, or the one already queued or running.
    """
    return _week_replan(start_week_replan(runner_of(request)))


def read_latest_week_replan(request: Request) -> WeekReplanJobAnswer:
    """Read the new version of this week asked for last, to resume a screen closed meanwhile.

    Args:
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _week_replan(latest_job_of(runner_of(request), JobKind.WEEK_REPLAN, WeekReplan))


def read_week_replan(job_id: uuid.UUID, request: Request) -> WeekReplanJobAnswer:
    """Poll a job planning the rest of this week again.

    Args:
        job_id: The job's identifier.
        request: The request, for the application's jobs.

    Returns:
        The job.
    """
    return _week_replan(job_of(runner_of(request), JobKind.WEEK_REPLAN, str(job_id), WeekReplan))


def _week_proposal(job: TypedJob[WeekProposal]) -> WeekProposalJobAnswer:
    """Answer a week proposal job.

    Args:
        job: The job.

    Returns:
        The answer.
    """
    return WeekProposalJobAnswer(**common_fields(job), result=job.result)


def _week_replan(job: TypedJob[WeekReplan]) -> WeekReplanJobAnswer:
    """Answer a job planning this week again.

    Args:
        job: The job.

    Returns:
        The answer.
    """
    return WeekReplanJobAnswer(**common_fields(job), result=job.result)


WEEK_JOB_ROUTES = (
    JobRoutes(
        path="/week-proposals",
        start=start_next_week_proposal,
        latest=read_latest_week_proposal,
        read=read_week_proposal,
        answer=WeekProposalJobAnswer,
        start_errors=START_ERRORS,
    ),
    JobRoutes(
        path="/week-replans",
        start=start_this_week_replan,
        latest=read_latest_week_replan,
        read=read_week_replan,
        answer=WeekReplanJobAnswer,
        start_errors=START_ERRORS,
    ),
)
"""The routes of each kind of job on weeks."""
