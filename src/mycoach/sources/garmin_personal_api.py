"""Read activities from the official Garmin Connect Personal API.

The Personal API is Garmin's read-only access for a person's own data. A personal key,
created in Garmin Connect settings, is exchanged for a bearer token valid 24 hours.
Reference: https://developer.garmin.com/gc-developer-program/personal/swagger-docs/
"""

from datetime import date, datetime
from typing import Any, Self

import httpx
from pydantic import AliasPath, BaseModel, ConfigDict, Field, ValidationError

from mycoach.activities import Activity, SportFamily
from mycoach.errors import (
    ActivitySourceAuthError,
    ActivitySourceError,
    ActivitySourceRateLimitError,
    ErrorValues,
    SourceStep,
)

SOURCE_NAME = "garmin_connect"
"""Value of `Activity.source` for activities read by this adapter."""

SOURCE_LABEL = "Garmin"
"""How the athlete names this activity source."""

NAMED = ErrorValues(source=SOURCE_LABEL)
"""What an error of this source names when it failed at no step of a fetch."""

BASE_URL = "https://personal.connectapi.garmin.com"
"""Personal API host for accounts outside China."""

TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"  # noqa: S105  # nosec B105
"""Endpoint exchanging the personal key for a bearer token."""

ACTIVITY_SEARCH_PATH = "/activitylist-service/activities/search/activities"
"""Endpoint listing activity summaries with filters and pagination."""

ACTIVITY_FILE_PATH = "/download-service/files/activity/{activity_id}"
"""Endpoint returning the original activity file, zipped."""

PAGE_SIZE = 99
"""Activities requested per page: the API default, kept to stay within its usual limits."""

REQUEST_TIMEOUT_S = 30.0
"""Seconds before a request to the API is abandoned."""

HTTP_UNAUTHORIZED = 401
"""Status code for a missing, expired or revoked key or token."""

HTTP_FORBIDDEN = 403
"""Status code for a key or token without access to the resource."""

HTTP_TOO_MANY_REQUESTS = 429
"""Status code for throttled requests."""


SPORT_FAMILIES = {
    "running": SportFamily.RUNNING,
    "trail_running": SportFamily.RUNNING,
    "street_running": SportFamily.RUNNING,
    "track_running": SportFamily.RUNNING,
    "treadmill_running": SportFamily.RUNNING,
    "indoor_running": SportFamily.RUNNING,
    "virtual_run": SportFamily.RUNNING,
    "ultra_run": SportFamily.RUNNING,
    "hiking": SportFamily.HIKING,
    "walking": SportFamily.HIKING,
    "cycling": SportFamily.CYCLING,
    "road_biking": SportFamily.CYCLING,
    "mountain_biking": SportFamily.CYCLING,
    "gravel_cycling": SportFamily.CYCLING,
    "indoor_cycling": SportFamily.CYCLING,
    "virtual_ride": SportFamily.CYCLING,
    "lap_swimming": SportFamily.SWIMMING,
    "open_water_swimming": SportFamily.SWIMMING,
    "strength_training": SportFamily.STRENGTH,
}
"""Garmin activity type keys mapped to sport families. Unlisted keys are `OTHER`."""


NO_SENSOR_READING = 0.0
"""What Garmin writes for a heart rate or a power when no sensor recorded it."""


def _sensed(value: float | None) -> float | None:
    """Read a sensor measurement, which Garmin writes as zero when no sensor recorded it.

    Args:
        value: The measurement Garmin gave.

    Returns:
        The measurement, None when Garmin gave none or a zero.
    """
    return None if value is None or value == NO_SENSOR_READING else value


class GarminActivityPayload(BaseModel):
    """Fields MyCoach reads from one activity summary of the activity search.

    Validates the payload at the boundary. Unknown fields are ignored; the raw payload
    is kept separately by the caller.
    """

    model_config = ConfigDict(extra="ignore")

    activity_id: int = Field(validation_alias="activityId")
    activity_name: str | None = Field(default=None, validation_alias="activityName")
    start_time_local: datetime = Field(validation_alias="startTimeLocal")
    type_key: str = Field(validation_alias=AliasPath("activityType", "typeKey"))
    duration: float = Field(validation_alias="duration")
    moving_duration: float | None = Field(default=None, validation_alias="movingDuration")
    distance: float | None = Field(default=None, validation_alias="distance")
    elevation_gain: float | None = Field(default=None, validation_alias="elevationGain")
    elevation_loss: float | None = Field(default=None, validation_alias="elevationLoss")
    min_elevation: float | None = Field(default=None, validation_alias="minElevation")
    max_elevation: float | None = Field(default=None, validation_alias="maxElevation")
    average_hr: float | None = Field(default=None, validation_alias="averageHR")
    max_hr: float | None = Field(default=None, validation_alias="maxHR")
    normalized_power: float | None = Field(default=None, validation_alias="normPower")

    def to_activity(self) -> Activity:
        """Convert the payload into a source-neutral activity.

        Returns:
            The activity, with `None` wherever Garmin gave no value.
        """
        return Activity(
            source=SOURCE_NAME,
            source_id=str(self.activity_id),
            name=self.activity_name,
            sport=self.type_key,
            sport_family=SPORT_FAMILIES.get(self.type_key, SportFamily.OTHER),
            start_local=self.start_time_local,
            duration_s=self.duration,
            moving_duration_s=self.moving_duration,
            distance_m=self.distance,
            elevation_gain_m=self.elevation_gain,
            elevation_loss_m=self.elevation_loss,
            min_elevation_m=self.min_elevation,
            max_elevation_m=self.max_elevation,
            average_hr_bpm=_sensed(self.average_hr),
            max_hr_bpm=_sensed(self.max_hr),
            normalized_power_w=_sensed(self.normalized_power),
        )


def parse_activity(raw: dict[str, Any]) -> Activity:
    """Validate one raw activity summary and convert it.

    Args:
        raw: One item of the activity search, as returned by the API.

    Returns:
        The validated activity.

    Raises:
        ActivitySourceError: The payload is not an object, misses a required field or has
            a wrong type.
    """
    if not isinstance(raw, dict):
        raise ActivitySourceError("A Garmin activity payload is not a JSON object", values=NAMED)
    try:
        return GarminActivityPayload.model_validate(raw).to_activity()
    except ValidationError as error:
        activity_id = raw.get("activityId", "unknown")
        raise ActivitySourceError(
            f"Garmin activity {activity_id} has an unexpected shape: {error}", values=NAMED
        ) from error


class GarminPersonalApiSource:
    """Authenticated, read-only access to one Garmin Connect account.

    Use as a context manager so the HTTP connections are closed.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = BASE_URL,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        """Prepare the source without contacting Garmin.

        Args:
            api_key: Personal API key. Secret: never log or commit it.
            base_url: API host.
            transport: HTTP transport; tests pass a mock transport.
        """
        self._api_key = api_key
        self._http = httpx.Client(base_url=base_url, timeout=REQUEST_TIMEOUT_S, transport=transport)
        self._bearer_token: str | None = None

    def __enter__(self) -> Self:
        """Open the source.

        Returns:
            The source itself.
        """
        return self

    def __exit__(self, *_: object) -> None:
        """Close the HTTP connections, whatever happened in the block.

        Args:
            *_: Exception details passed by the `with` statement, unused.
        """
        self._http.close()

    def connect(self) -> None:
        """Exchange the personal key for a bearer token.

        Raises:
            ActivitySourceAuthError: The key is unknown, expired or deleted.
            ActivitySourceRateLimitError: Garmin throttled the request.
            ActivitySourceError: Garmin could not be reached or answered with an error.
        """
        response = self._send(
            SourceStep.KEY_EXCHANGE,
            "token exchange",
            "POST",
            TOKEN_PATH,
            headers={"Accept": "*/*", "Authorization": f"ApiKey {self._api_key}"},
        )
        self._bearer_token = response.text.strip()

    def fetch_raw_activities(self, start: date, end: date) -> list[dict[str, Any]]:
        """Read every activity that started between two dates, both included.

        Args:
            start: First day of the window, in the athlete's local time.
            end: Last day of the window, in the athlete's local time.

        Returns:
            The raw activity summaries, oldest first, exactly as Garmin returned them.

        Raises:
            ActivitySourceError: Not connected, or Garmin failed to answer.
        """
        activities: list[dict[str, Any]] = []
        while True:
            page = self._get_json(
                SourceStep.ACTIVITY_SEARCH,
                "activity search",
                ACTIVITY_SEARCH_PATH,
                params={
                    "startDate": start.isoformat(),
                    "endDate": end.isoformat(),
                    "sortOrder": "asc",
                    "start": len(activities),
                    "limit": PAGE_SIZE,
                },
            )
            if not isinstance(page, list):
                raise ActivitySourceError(
                    "Garmin activity search did not return a list",
                    values=_at(SourceStep.ACTIVITY_SEARCH),
                )
            activities.extend(page)
            if len(page) < PAGE_SIZE:
                return activities

    def download_original(self, source_id: str) -> bytes:
        """Download the original file of one activity: a zip holding the FIT file.

        Args:
            source_id: Garmin activity identifier.

        Returns:
            The zip content.

        Raises:
            ActivitySourceError: Not connected, or Garmin failed to answer.
        """
        response = self._send(
            SourceStep.ACTIVITY_DOWNLOAD,
            f"download of activity {source_id}",
            "GET",
            ACTIVITY_FILE_PATH.format(activity_id=source_id),
            headers=self._bearer_headers("*/*"),
        )
        return response.content

    def _get_json(
        self, step: SourceStep, operation: str, path: str, params: dict[str, str | int]
    ) -> Any:
        """Send an authenticated GET and decode its JSON body.

        Args:
            step: The step of the fetch the call makes.
            operation: Short description of the call, for error messages.
            path: Endpoint path.
            params: Query parameters.

        Returns:
            The decoded JSON body.

        Raises:
            ActivitySourceError: The call failed or the body is not JSON.
        """
        response = self._send(
            step,
            operation,
            "GET",
            path,
            headers=self._bearer_headers("application/json"),
            params=params,
        )
        try:
            return response.json()
        except ValueError as error:
            raise ActivitySourceError(
                f"Garmin {operation} returned invalid JSON", values=_at(step)
            ) from error

    def _bearer_headers(self, accept: str) -> dict[str, str]:
        """Build the headers of an authenticated request.

        Args:
            accept: Expected media type.

        Returns:
            Accept and Authorization headers.

        Raises:
            ActivitySourceError: `connect` was not called successfully.
        """
        if self._bearer_token is None:
            raise ActivitySourceError(
                "Garmin Personal API source used before connect()", values=NAMED
            )
        return {"Accept": accept, "Authorization": f"Bearer {self._bearer_token}"}

    def _send(
        self,
        step: SourceStep,
        operation: str,
        method: str,
        path: str,
        headers: dict[str, str],
        params: dict[str, str | int] | None = None,
    ) -> httpx.Response:
        """Send one request and turn failures into domain errors.

        Args:
            step: The step of the fetch the call makes.
            operation: Short description of the call, for error messages.
            method: HTTP method.
            path: Endpoint path.
            headers: Request headers.
            params: Query parameters, if any.

        Returns:
            The successful response.

        Raises:
            ActivitySourceAuthError: On 401 or 403.
            ActivitySourceRateLimitError: On 429.
            ActivitySourceError: On any other failure, including network errors.
        """
        try:
            response = self._http.request(method, path, headers=headers, params=params)
        except httpx.HTTPError as error:
            raise ActivitySourceError(
                f"Garmin {operation} failed: {error}", values=_at(step)
            ) from error
        if response.is_success:
            return response
        message = f"Garmin {operation} failed with HTTP {response.status_code}"
        if response.status_code in (HTTP_UNAUTHORIZED, HTTP_FORBIDDEN):
            raise ActivitySourceAuthError(
                f"{message}: check that the personal API key exists and has not expired",
                values=_at(step),
            )
        if response.status_code == HTTP_TOO_MANY_REQUESTS:
            raise ActivitySourceRateLimitError(f"{message}: retry later", values=_at(step))
        raise ActivitySourceError(message, values=_at(step))


def _at(step: SourceStep) -> ErrorValues:
    """Name this source and the step of the fetch an error was met at.

    Args:
        step: The step.

    Returns:
        What the error names.
    """
    return ErrorValues(source=SOURCE_LABEL, step=step)
