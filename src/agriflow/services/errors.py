"""Business errors. The API (Phase 4) maps these to HTTP status codes."""


class NotFoundError(Exception):
    """The requested farm, field or crop does not exist."""


class BusinessRuleError(Exception):
    """A business rule was broken, e.g. a field pointing at a farm that doesn't exist."""
