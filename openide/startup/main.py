# Copyright (c) 2021 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:words renderable
# spell-checker:ignore levelname

from __future__ import annotations

# System imports
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, cast

# Third-party imports
from lookups import Lookup

# Local imports
from openide.config import Config, load_config
from openide.services import PackageLifecycle
from openide.utils import SingletonMeta

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from logging import LogRecord
    from typing import Any, Final, Literal

    from PySide6.QtGui import QScreen
    from PySide6.QtWidgets import QMainWindow
    from rich.console import ConsoleRenderable
    from rich.style import Style
    from rich.table import Table
    from rich.traceback import Traceback

__all__: Final = (
    'CustomLogLevel',
    'IDEApplication',
    'LogOptions',
    'WindowGeometry',
)

_logger = logging.getLogger(__name__)


# TODO: Loading from user config/saved state
@dataclass(frozen=True, kw_only=True)
class WindowGeometry:
    mode: Literal['maximized', 'minimized', 'fullscreen'] | None = None
    width: int | Callable[[QScreen], int] | None = (
        lambda screen: screen.availableGeometry().width() // 3
    )
    height: int | Callable[[QScreen], int] | None = (
        lambda screen: screen.availableGeometry().height() // 2
    )
    x: int | Callable[[QScreen], int] | None = None
    y: int | Callable[[QScreen], int] | None = None

    def show_window(self, window: QMainWindow) -> None:
        screen = window.screen()

        width = self.width(screen) if callable(self.width) else self.width
        height = self.height(screen) if callable(self.height) else self.height
        if (width is not None) or (height is not None):
            window.resize(width or window.width(), height or window.height())

        x = self.x(screen) if callable(self.x) else self.x
        y = self.y(screen) if callable(self.y) else self.y
        if (x is not None) or (y is not None):
            window.move(x or window.x(), y or window.y())

        match self.mode:
            case 'maximized':
                window.showMaximized()
            case 'minimized':
                window.showMinimized()
            case 'fullscreen':
                window.showFullScreen()
            case _:
                window.show()


@dataclass(frozen=True)
class CustomLogLevel:
    level: int
    name: str
    style: Style | None


@dataclass(frozen=True, kw_only=True)
class LogOptions:
    log_format: str | None = None
    default_log_level: int = logging.INFO
    custom_log_levels: Iterable[CustomLogLevel] = field(default_factory=tuple)
    rich_logging: bool = True
    rich_handler_kwargs: dict[str, Any] | None = None

    def setup_logger(self) -> None:
        for log_level in self.custom_log_levels:
            logging.addLevelName(log_level.level, log_level.name)
        logging.basicConfig(level=self.default_log_level)

        logger = logging.getLogger()
        logger.setLevel(self.default_log_level)
        for handler in logger.handlers:
            logger.removeHandler(handler)

        if self.rich_logging:
            # Avoid globally importing rich and stuffs if not necessary
            import random  # noqa: PLC0415

            import listeners  # noqa: PLC0415
            import lookups  # noqa: PLC0415
            from rich.color import ANSI_COLOR_NAMES  # noqa: PLC0415
            from rich.default_styles import DEFAULT_STYLES  # noqa: PLC0415
            from rich.style import Style  # noqa: PLC0415
            from rich.text import Text  # noqa: PLC0415
            from typing_extensions import override  # noqa: PLC0415

            import openide  # noqa: PLC0415

            # A bit hacky to manipulate DEFAULT_STYLES...
            # NB: It does not work if rich.logging is imported before!
            for log_level in self.custom_log_levels:
                DEFAULT_STYLES[f'logging.level.{log_level.name.lower()}'] = (
                    log_level.style or Style.null()
                )

            from rich.logging import RichHandler  # noqa: PLC0415

            log_format = self.log_format or '{message}'
            formatter = logging.Formatter(fmt=log_format, style='{', datefmt='[%X]')

            rich_handler_kwargs = dict(self.rich_handler_kwargs or {})
            rich_handler_kwargs.setdefault('rich_tracebacks', True)
            rich_handler_kwargs.setdefault('tracebacks_suppress', (lookups, listeners, openide))

            class CustomRichHandler(RichHandler):
                def __init__(self, *args: Any, **kwargs: Any) -> None:
                    self.__thread_styles: dict[str, Style] = {}
                    super().__init__(*args, **kwargs)

                @override
                def render(
                    self,
                    *,
                    record: LogRecord,
                    traceback: Traceback | None,
                    message_renderable: ConsoleRenderable,
                ) -> ConsoleRenderable:
                    output = super().render(
                        record=record,
                        traceback=traceback,
                        message_renderable=message_renderable,
                    )
                    output = cast('Table', output)

                    thread_name = record.threadName or ''
                    if (thread_style := self.__thread_styles.get(thread_name)) is None:
                        thread_style = Style(color=random.choice(tuple(ANSI_COLOR_NAMES.keys())))  # noqa: S311
                        self.__thread_styles[thread_name] = thread_style

                    output.add_column(style=thread_style, width=10)
                    column = output.columns.pop()
                    column._cells.append(Text(thread_name))

                    target_index = 0  # 1 if self._log_render.show_time else 0
                    output.columns.insert(target_index, column)
                    for i in range(target_index, len(output.columns)):
                        output.columns[i]._index = i

                    return output

            handler = CustomRichHandler(**rich_handler_kwargs)

        else:
            log_format = self.log_format or '{levelname:<7}: {threadName}: {name}: {message}'
            formatter = logging.Formatter(fmt=log_format, style='{')
            handler = logging.StreamHandler(sys.stdout)

        handler.setFormatter(formatter)
        logger.addHandler(handler)


class IDEApplication(metaclass=SingletonMeta):
    def __init__(
        self,
        app_name: str | None = None,
        *,
        window_geometry: WindowGeometry | None = None,
        log_options: LogOptions | None = None,
    ) -> None:
        self.__gui_started = False

        if app_name:
            self.__app_name = app_name
        else:
            self.__app_name = Path(sys.argv[0]).stem

        self.__packages_lifecycle: set[PackageLifecycle] = set()

        super().__init__()

        log_options = log_options or LogOptions()
        log_options.setup_logger()

        self._config = load_config(
            lambda package_name, _: _logger.info('Loading config for package %s', package_name),
        )

        self.__geometry = window_geometry or WindowGeometry()

    @property
    def app_name(self) -> str:
        return self.__app_name

    def is_targeted(self, element_id: str, target_apps: list[str] | None) -> bool:
        """
        Check if an element declared in the config is meant to target this application.

        This is a default implementation only checking if our app_name appears in the
        target_apps of the element.

        An application wishing to change that default behaviour can sub-class us,
        and reimplement this method.
        """
        if not target_apps:
            # If the element did not specify anything, it is for every app.
            return True

        return self.app_name in target_apps

    @property
    def config(self) -> Config:
        return self._config

    def __do_lifecycle_restore(self) -> None:
        for package in Lookup.get_default().lookup_all(PackageLifecycle):
            if package in self.__packages_lifecycle:
                # This is in case one of the implementation register itself
                # on the main lookup, it would appear twice here
                continue

            _logger.info('Restoring %s', package)
            try:
                package.restored()
            except BaseException:
                _logger.exception('Error while restoring %s', package)
            else:
                self.__packages_lifecycle.add(package)

    def __do_lifecycle_closing(self) -> bool:
        accepts_close = True
        for package in self.__packages_lifecycle:
            _logger.info('Closing %s', package)
            try:
                package_accepts_close = package.closing()
                if not package_accepts_close:
                    _logger.warning('%s package did not accept closing', package)

                accepts_close = accepts_close and package_accepts_close
            except BaseException:
                _logger.exception('Error while closing %s', package)

        return accepts_close

    accepts_close = __do_lifecycle_closing

    def __do_lifecycle_close(self) -> None:
        for package in self.__packages_lifecycle:
            _logger.info('Close %s', package)
            try:
                package.close()
            except BaseException:
                _logger.exception('Error while closing %s', package)

    def start(self) -> None:
        _logger.info('Starting application %s', self.app_name)
        # For now, only supporting GUI mode. CLI mode will come later
        self.gui_start()

    def gui_start(self) -> None:
        from PySide6.QtCore import Qt  # noqa: PLC0415
        from PySide6.QtWidgets import QApplication  # noqa: PLC0415

        from openide.lookup import MainLookup  # noqa: PLC0415
        from openide.processing import RequestProcessor  # noqa: PLC0415
        from openide.services import WindowManager  # noqa: PLC0415

        if self.__gui_started:
            _logger.warning('Attempting to start GUI but it is already started')
            return
        self.__gui_started = True

        # TODO: Set Look and feel

        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, on=True)  # Avoids pesky warning
        self._qt_app = QApplication(sys.argv)
        try:
            MainLookup().register(self._qt_app)

            # PackageLifecycle.restore()
            self.__do_lifecycle_restore()
            # PackageLifecycle.close()
            self._qt_app.aboutToQuit.connect(self.__do_lifecycle_close)
            # NB: For PackageLifecycle.closing(), the QMainWindow has to call our accepts_close()

            # Load main window
            self._main_window = WindowManager()  # pyright: ignore[reportAbstractUsage]
            if self._main_window is None:
                msg = 'No WindowManager found. Are the services, config, and/or lookups setup correctly?'
                raise RuntimeError(msg)  # noqa: TRY301
            self._main_window.load()

            self.__geometry.show_window(self._main_window)

            # Off to Qt
            self._qt_app.exec()

        except BaseException:
            self._qt_app.exit()
            raise

        finally:
            RequestProcessor._RequestProcessor__shutdown_default(wait=True, cancel_futures=True)


if __name__ == '__main__':
    app = IDEApplication()
    app.start()
