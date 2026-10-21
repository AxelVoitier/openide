# Copyright (c) 2025 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:enableCompoundWords
# spell-checker:words
# spell-checker:ignore qabc
""""""

from __future__ import annotations

# System imports
import logging
from abc import abstractmethod
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Generic, TypeVar

# Third-party imports
from PySide6.QtCore import Signal

# Local imports
from openide.utils_qt import QABC

from .properties import (
    Property,
    PropertySet,
    PropertySetModificationKind,
    Sheet,
    SheetModificationKind,
)

PropertySetItem = TypeVar('PropertySetItem')
PropertyItem = TypeVar('PropertyItem')
if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Final


__all__: Final = ('AbstractSheetUser',)

_logger = logging.getLogger(__name__)


class AbstractSheetUser(
    QABC,
    # QObject,  # NB: We expect subclasses to descend from QObject
    Generic[PropertySetItem, PropertyItem],
):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.__sheet: Sheet | None = None
        self.__prop_set_to_item: dict[PropertySet, PropertySetItem] = {}
        self.__prop_to_item: dict[Property[Any], PropertyItem] = {}
        self.__show_expert = False
        self.__show_hidden = False

        super().__init__(*args, **kwargs)

        self.__add_property_set_signal.connect(self.__add_property_set)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        self.__remove_property_set_signal.connect(self.__remove_property_set)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        self.__add_property_signal.connect(self.__add_property)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        self.__remove_property_signal.connect(self.__remove_property)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        self.__property_event_signal.connect(self.__property_event)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]

    @property
    def show_expert(self) -> bool:
        return self.__show_expert

    @show_expert.setter
    def show_expert(self, value: bool) -> None:
        self.__show_expert = value

        # Crude. Maybe there is a way to do a refresh by insertions/deletions?
        self.set_sheet(self.__sheet)

    @property
    def show_hidden(self) -> bool:
        return self.__show_hidden

    @show_hidden.setter
    def show_hidden(self, value: bool) -> None:
        self.__show_hidden = value

        # Crude. Maybe there is a way to do a refresh by insertions/deletions?
        self.set_sheet(self.__sheet)

    #
    # Sheets
    #

    # Can run in any thread
    def set_sheet(self, sheet: Sheet | None) -> None:
        if self.__sheet is not None:
            self.__clear_sheet()
            self.__sheet.listeners -= self.__sheet_event

        if sheet is None:
            return

        for prop_set in sheet.property_sets:
            self.__add_property_set_signal.emit(prop_set)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]

        sheet.listeners += self.__sheet_event
        self.__sheet = sheet

    # Can run in any thread
    def __clear_sheet(self) -> None:
        # NB: Capture it in tuple because it is going to change size during operation
        for prop_set in tuple(self.__prop_set_to_item):
            self.__remove_property_set_signal.emit(prop_set)

        assert not self.__prop_set_to_item
        assert not self.__prop_to_item

    # Can run in any thread
    @contextmanager
    def __sheet_event(
        self,
        sheet: Sheet,
        kind: SheetModificationKind,
        old_prop_set: PropertySet | None,
        new_prop_set: PropertySet | None,
    ) -> Iterator[None]:
        match kind:
            case SheetModificationKind.RemovePropertySet | SheetModificationKind.ReplacePropertySet:
                assert old_prop_set is not None, 'Cannot remove a None property set'
                self.__remove_property_set_signal.emit(old_prop_set)
            case SheetModificationKind.ClearAllPropertySet:
                for prop_set in sheet.property_sets:
                    self.__remove_property_set_signal.emit(prop_set)
            case _:
                pass

        yield

        match kind:
            case SheetModificationKind.AddPropertySet | SheetModificationKind.ReplacePropertySet:
                assert new_prop_set is not None, 'Cannot add a None property'
                self.__add_property_set_signal.emit(new_prop_set)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
            case _:
                pass

    #
    # Property Sets
    #

    __add_property_set_signal = Signal(PropertySet)

    # Runs only in the QObject thread
    def __add_property_set(self, prop_set: PropertySet) -> None:
        if prop_set.is_hidden and not self.__show_hidden:
            return
        if prop_set.is_expert and not self.__show_expert:
            return
        if not self._accept_property_set(prop_set):
            return

        with self._on_adding_property_set(prop_set) as item:
            for prop in prop_set.properties:
                self.__add_property(prop, item)

            self.__prop_set_to_item[prop_set] = item
            prop_set.listeners += self.__property_set_event

    # Runs only in the QObject thread
    def _accept_property_set(self, prop: PropertySet) -> bool:
        return True

    # Runs only in the QObject thread
    @contextmanager
    @abstractmethod
    def _on_adding_property_set(self, prop_set: PropertySet) -> Iterator[PropertySetItem]:
        raise NotImplementedError

    __remove_property_set_signal = Signal(PropertySet)

    # Runs only in the QObject thread
    def __remove_property_set(self, prop_set: PropertySet) -> None:
        if prop_set not in self.__prop_set_to_item:
            return

        with self._on_removing_property_set(prop_set, self.__prop_set_to_item[prop_set]):
            prop_set.listeners -= self.__property_set_event
            for prop in prop_set.properties:
                self.__remove_property(prop)
            del self.__prop_set_to_item[prop_set]

    # Runs only in the QObject thread
    @contextmanager
    @abstractmethod
    def _on_removing_property_set(
        self,
        prop_set: PropertySet,
        item: PropertySetItem,
    ) -> Iterator[None]:
        raise NotImplementedError

    # Can run in any thread
    def _get_property_set_item(self, prop_set: PropertySet) -> PropertySetItem:
        return self.__prop_set_to_item[prop_set]

    # Can run in any thread
    @contextmanager
    def __property_set_event(
        self,
        prop_set: PropertySet,
        kind: PropertySetModificationKind,
        old_prop: Property[Any] | None,
        new_prop: Property[Any] | None,
    ) -> Iterator[None]:
        match kind:
            case (
                PropertySetModificationKind.RemoveProperty
                | PropertySetModificationKind.ReplaceProperty
            ):
                assert old_prop is not None, 'Cannot remove a None property'
                self.__remove_property_signal.emit(old_prop)
            case PropertySetModificationKind.ClearAllProperties:
                for prop in prop_set.properties:
                    self.__remove_property_signal.emit(prop)
            case _:
                pass

        yield

        match kind:
            case (
                PropertySetModificationKind.AddProperty
                | PropertySetModificationKind.ReplaceProperty
            ):
                assert new_prop is not None, 'Cannot add a None property'
                parent_item = self.__prop_set_to_item[prop_set]
                self.__add_property_signal.emit(new_prop, parent_item)
            case _:
                pass

    #
    # Properties
    #

    __add_property_signal = Signal(Property, object)

    # Runs only in the QObject thread
    def __add_property(self, prop: Property[Any], parent_item: PropertySetItem) -> None:
        if prop.is_hidden and not self.__show_hidden:
            return
        if prop.is_expert and not self.__show_expert:
            return
        if not self._accept_property(prop):
            return

        with self._on_adding_property(prop, parent_item) as item:
            self.__prop_to_item[prop] = item
            prop.listeners += self.__prop_event_callback

    # Runs only in the QObject thread
    def _accept_property(self, prop: Property[Any]) -> bool:
        return True

    # Runs only in the QObject thread
    @contextmanager
    @abstractmethod
    def _on_adding_property(
        self,
        prop: Property[Any],
        parent_item: PropertySetItem,
    ) -> Iterator[PropertyItem]:
        raise NotImplementedError

    __remove_property_signal = Signal(Property)

    # Runs only in the QObject thread
    def __remove_property(self, prop: Property[Any]) -> None:
        if prop not in self.__prop_to_item:
            return

        with self._on_removing_property(prop, self.__prop_to_item[prop]):
            prop.listeners -= self.__prop_event_callback
            del self.__prop_to_item[prop]

    # Runs only in the QObject thread
    @contextmanager
    @abstractmethod
    def _on_removing_property(self, prop: Property[Any], item: PropertyItem) -> Iterator[None]:
        raise NotImplementedError

    # Can run in any thread
    def _get_property_item(self, prop: Property[Any]) -> PropertyItem:
        return self.__prop_to_item[prop]

    # Can run in any thread
    def __prop_event_callback(
        self,
        prop: Property[Any],
        attr_name: str,
        old_value: Any | None,  # noqa: ANN401
        new_value: Any,  # noqa: ANN401
    ) -> None:
        # NB: It is realistically possible that the property gets removed between
        # this emit call and the actual realisation of the call in the QObject thread.
        # Eg. when user change views, but the old view was using frequently refreshing properties.
        # If we were to "preload" the item right now, and call the user _on_property_event
        # later through a signal, it would then lead to a race condition where the user
        # call would end up using a deleted item.
        # To avoid that, we do that gymnastic in a trampoline call here (__property_event),
        # where we will be silently filtering out that case.
        # This should avoid having to use locks by instead reusing the fact that QObject
        # thread should process its signals somewhat sequentially (and at least "atomically").
        # One assumption we are making here is that it is fine for a sheet user to miss
        # a property event for a property that gets removed anyway.
        self.__property_event_signal.emit(prop, attr_name, old_value, new_value)

    __property_event_signal = Signal(Property, str, object, object)

    # Runs only in the QObject thread
    def __property_event(
        self,
        prop: Property[Any],
        attr_name: str,
        old_value: Any | None,  # noqa: ANN401
        new_value: Any,  # noqa: ANN401
    ) -> None:
        if (item := self.__prop_to_item.get(prop)) is None:
            # Silently filtering out the case of the property that gets deleted since
            # we had been registered for execution in the QObject thread.
            return
        self._on_property_event(prop, attr_name, old_value, new_value, item)

    # Runs only in the QObject thread
    @abstractmethod
    def _on_property_event(
        self,
        prop: Property[Any],
        attr_name: str,
        old_value: Any | None,  # noqa: ANN401
        new_value: Any,  # noqa: ANN401
        item: PropertyItem,
    ) -> None:
        raise NotImplementedError
