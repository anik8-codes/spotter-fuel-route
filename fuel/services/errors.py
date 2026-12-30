class PlanningError(Exception):
    """A request we understood but cannot fulfil."""

    status_code = 422


class LocationError(PlanningError):
    status_code = 400


class UpstreamError(PlanningError):
    status_code = 502
