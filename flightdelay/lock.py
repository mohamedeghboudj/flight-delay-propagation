"""Holdout gate. Default deny until the freeze protocol is satisfied."""


def authorize(release):
    raise PermissionError("March locked")
