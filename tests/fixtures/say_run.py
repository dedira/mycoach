"""A message sent to the coach through the API, shared by the scenario steps that send it."""

import uuid
from dataclasses import dataclass
from typing import Any

from mycoach.facts import ProcessingOutcome
from mycoach.job_store import JobStatus
from tests.functional.product import Product

MESSAGES = "/messages"
"""Route of the message jobs."""


@dataclass
class SayRun:
    """One message sent to the coach and what came of it.

    Attributes:
        text: The message.
        job: Its job, once it ended.
    """

    text: str = ""
    job: dict[str, Any] | None = None

    def send(self, product: Product, text: str) -> None:
        """Send a message, as the chat does, and wait until it is processed.

        Args:
            product: The product's API.
            text: The athlete's words.
        """
        self.text = text
        self.job = product.run_job(MESSAGES, {"message_id": str(uuid.uuid4()), "text": text})

    def reply(self) -> dict[str, Any]:
        """Return what came of the message, once processed.

        Returns:
            The result of its job.
        """
        assert self.job is not None
        assert self.job["status"] == JobStatus.SUCCEEDED, self.job["failure"]
        reply: dict[str, Any] = self.job["result"]
        return reply

    def understood(self) -> dict[str, Any]:
        """Return what came of the message, checking the coach understood it.

        Returns:
            The result of its job.
        """
        reply = self.reply()
        assert reply["outcome"] == ProcessingOutcome.UNDERSTOOD
        return reply
