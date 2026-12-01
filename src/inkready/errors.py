"""Errors a caller can fix by changing inputs or options."""


class InkreadyError(ValueError):
    """Raised for bad files, unknown options, or a layout that cannot fit."""
