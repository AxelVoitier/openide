# Copyright (c) 2025 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:enableCompoundWords
# spell-checker:words
# spell-checker:ignore
""""""

from __future__ import annotations

# System imports
import logging
from concurrent.futures import Executor, Future
from typing import TYPE_CHECKING, ParamSpec, TypeVar

# Third-party imports
from PySide6.QtCore import QCoreApplication, QTimer
from typing_extensions import override

# Local imports

P = ParamSpec('P')
R_co = TypeVar('R_co', covariant=True)
if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Final

    from PySide6.QtCore import QObject

__all__: Final = ('QSingleShotExecutor',)

_logger = logging.getLogger(__name__)
# _logger.setLevel(logging.DEBUG)


class QSingleShotExecutor(Executor):
    def __init__(self, context: QObject | None = None, delay_msec: int = 0) -> None:
        super().__init__()

        self._context = context or QCoreApplication.instance()
        self._delay = delay_msec

    @override  # Executor
    def submit(self, fn: Callable[P, R_co], *args: P.args, **kwargs: P.kwargs) -> Future[R_co]:
        future = Future[R_co]()

        def functor() -> None:
            if future.cancelled():
                future.set_running_or_notify_cancel()
                return

            _logger.debug('Executing single-shot task: fn=%s, args=%s, kwargs=%s', fn, args, kwargs)
            try:
                result = fn(*args, **kwargs)
            except BaseException as exc:  # noqa: BLE001
                future.set_exception(exc)
                _logger.debug('Single-shot task exception: %s', exc, exc_info=exc)
            else:
                future.set_result(result)
                _logger.debug('Single-shot task result: result=%s', result)

        _logger.debug('Registering single-shot task: fn=%s, args=%s, kwargs=%s', fn, args, kwargs)
        if (context := self._context) is not None:
            QTimer.singleShot(self._delay, context, functor)
        else:
            QTimer.singleShot(self._delay, functor)

        return future

    @override  # Executor
    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        _logger.warning('TODO')
