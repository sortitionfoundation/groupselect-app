"""Translate library errors into application errors at the boundary."""

from collections.abc import Iterator
from contextlib import contextmanager

from datahandling import DataHandlingError

from base_app.errors import UserError


@contextmanager
def user_errors() -> Iterator[None]:
    """Turn `DataHandlingError`s (user-caused) into `UserError`s.

    Anything else that escapes is a bug and stays an internal error.
    """
    try:
        yield
    except DataHandlingError as ex:
        raise UserError(str(ex)) from ex
