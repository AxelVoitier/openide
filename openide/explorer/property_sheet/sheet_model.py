# Copyright (c) 2025 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:enableCompoundWords
# spell-checker:words
# spell-checker:ignore pset descr qabc
""""""

from __future__ import annotations

# System imports
import logging
from contextlib import contextmanager
from enum import Enum, IntEnum
from types import NoneType, UnionType
from typing import TYPE_CHECKING, Literal, Union, TypeVar, get_origin, overload, override

# Third-party imports
from PySide6.QtCore import QModelIndex, QPersistentModelIndex, Qt, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel

from openide.nodes import AbstractSheetUser

# Local imports


if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Any, Final

    from openide.nodes import Property, PropertySet

__all__: Final = (
    'PropertyRole',
    'SheetModel',
)

_logger = logging.getLogger(__name__)


class PropertyRole(IntEnum):
    PropertyObject = Qt.ItemDataRole.UserRole
    PropEnumClass = Qt.ItemDataRole.UserRole + 1
    PropIsNullable = Qt.ItemDataRole.UserRole + 2

    @overload
    def data(
        self: Literal[PropertyRole.PropertyObject],
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
    ) -> Property[Any]: ...
    @overload
    def data(
        self: Literal[PropertyRole.PropEnumClass],
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
    ) -> type[Enum] | None: ...
    @overload
    def data(
        self: Literal[PropertyRole.PropIsNullable],
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
    ) -> bool | None: ...
    def data(self, item: QStandardItem | QModelIndex | QPersistentModelIndex) -> Any:
        return item.data(self)

    @overload
    def set_data(
        self: Literal[PropertyRole.PropertyObject],
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
        value: Property[Any],
    ) -> None: ...
    @overload
    def set_data(
        self: Literal[PropertyRole.PropEnumClass],
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
        value: type[Enum],
    ) -> None: ...
    @overload
    def set_data(
        self: Literal[PropertyRole.PropIsNullable],
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
        value: bool,  # noqa: FBT001
    ) -> None: ...
    def set_data(
        self,
        item: QStandardItem | QModelIndex | QPersistentModelIndex,
        value: Any,
    ) -> None:
        item.setData(value, role=self)


class _ValueItem(QStandardItem):
    @override
    def data(self, /, role: int = Qt.ItemDataRole.UserRole + 1) -> Any:
        if role == Qt.ItemDataRole.EditRole:
            prop = PropertyRole.PropertyObject.data(self)
            return prop.value

        return super().data(role)


class SheetModel(AbstractSheetUser[QStandardItem, QStandardItem], QStandardItemModel):
    section_span = Signal(int, QModelIndex, bool, arguments=['row', 'parent', 'span'])
    expand = Signal(QModelIndex, bool, arguments=['index', 'expanded'])

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.__currently_setting: set[Property[Any]] = set()
        self.__expanded_memory: dict[str, bool] = {}

        super().__init__(*args, **kwargs)

        self.setColumnCount(2)

    def expanded(self, index: QModelIndex) -> None:
        item = self.itemFromIndex(index)
        PropertyRole.PropertyObject.data(item)
        prop = PropertyRole.PropertyObject.data(item)
        self.__expanded_memory[prop.system_name] = True

    def collapsed(self, index: QModelIndex) -> None:
        item = self.itemFromIndex(index)
        prop = PropertyRole.PropertyObject.data(item)
        self.__expanded_memory[prop.system_name] = False

    # Runs only in the QObject thread
    @contextmanager
    @override  # AbstractSheetUser
    def _on_adding_property_set(self, prop_set: PropertySet) -> Iterator[QStandardItem]:
        item = QStandardItem(prop_set.display_name or '')
        item.setEditable(False)
        if descr := prop_set.short_description:
            item.setData(descr, Qt.ItemDataRole.ToolTipRole)
        item.setData(prop_set, role=Qt.ItemDataRole.UserRole)

        yield item

        self.appendRow([item])
        self.section_span.emit(item.row(), item.parent(), True)  # noqa: FBT003
        self.expand.emit(item.index(), self.__expanded_memory.get(prop_set.system_name, True))

    # Runs only in the QObject thread
    @contextmanager
    @override  # AbstractSheetUser
    def _on_removing_property_set(
        self,
        prop_set: PropertySet,
        item: QStandardItem,
    ) -> Iterator[None]:
        yield
        self.removeRow(item.row())

    # Runs only in the QObject thread
    @contextmanager
    @override  # AbstractSheetUser
    def _on_adding_property(
        self,
        prop: Property[Any],
        parent_item: QStandardItem,
    ) -> Iterator[QStandardItem]:
        descr = prop.short_description

        name_item = QStandardItem(prop.display_name or '')
        name_item.setEditable(False)
        if descr:
            name_item.setData(descr, Qt.ItemDataRole.ToolTipRole)

        value_item = _ValueItem()
        self._set_meta_data(prop, value_item)
        if prop.can_read:
            self._set_value_data(prop, value_item)

        yield value_item

        parent_item.appendRow([name_item, value_item])

    # Runs only in the QObject thread
    @contextmanager
    @override  # AbstractSheetUser
    def _on_removing_property(self, prop: Property[Any], item: QStandardItem) -> Iterator[None]:
        yield
        item.parent().removeRow(item.row())

    # Runs only in the QObject thread
    @override  # AbstractSheetUser
    def _on_property_event(
        self,
        prop: Property[Any],
        attr_name: str,
        old_value: Any | None,
        new_value: Any,
        item: QStandardItem,
    ) -> None:
        if prop in self.__currently_setting:
            return

        try:
            self._set_value_data(prop, item)
        except:
            _logger.error('(%s) Update on %s failed, with item=%s', self, item._name, item)

    def _set_meta_data(self, prop: Property[Any], item: QStandardItem) -> None:
        item.setData(prop, PropertyRole.PropertyObject)
        item.setEditable(prop.can_write)
        if prop.short_description:
            item.setData(prop.short_description, Qt.ItemDataRole.ToolTipRole)

        value_type: Any = prop.value_type
        if isinstance(value_type, UnionType) or (get_origin(value_type) is Union):
            for subtype in value_type.__args__:
                if subtype is NoneType:
                    item.setData(True, role=PropertyRole.PropIsNullable)
                elif isinstance(subtype, TypeVar):
                    subtype = subtype.__bound__  # noqa: PLW2901
                if issubclass(subtype, Enum):
                    item.setData(subtype, role=PropertyRole.PropEnumClass)

        elif issubclass(value_type, Enum):
            item.setData(value_type, role=PropertyRole.PropEnumClass)

        elif value_type is bool:
            item.setCheckable(True)

    def _set_value_data(
        self,
        prop: Property[Any],
        item: QStandardItem,
        role: int | None = None,
    ) -> None:
        if item.isCheckable():
            item.setData(
                Qt.CheckState.Checked if prop.value else Qt.CheckState.Unchecked,
                role if role is not None else Qt.ItemDataRole.CheckStateRole,
            )

        elif enum_cls := PropertyRole.PropEnumClass.data(item):
            value = prop.value
            if isinstance(value, Enum):
                value = display_value = value.name
            else:
                try:
                    value = display_value = enum_cls(value).name
                except ValueError:  # Guess that should be the only relevant exception type?
                    display_value = prop.display_value
            # item.setData(
            #     value,
            #     role=role if role is not None else Qt.ItemDataRole.EditRole,
            # )
            item.setData(
                display_value,
                role=role if role is not None else Qt.ItemDataRole.DisplayRole,
            )

        else:
            # item.setData(
            #     prop.value,
            #     role=role if role is not None else Qt.ItemDataRole.EditRole,
            # )
            item.setData(
                prop.display_value,
                role=role if role is not None else Qt.ItemDataRole.DisplayRole,
            )

    @override
    def setData(
        self,
        index: QModelIndex | QPersistentModelIndex,
        value: Any,
        /,
        role: int = Qt.ItemDataRole.EditRole,
    ) -> bool:
        # print(
        #     f'>>>>> setData {index = }, {value = } '
        #     f'({type(value)}), role={Qt.ItemDataRole(role).name}',
        # )
        if role not in (
            Qt.ItemDataRole.EditRole,
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.CheckStateRole,
        ):
            return super().setData(index, value, role)

        item = self.itemFromIndex(index)
        prop = PropertyRole.PropertyObject.data(item)

        if role == Qt.ItemDataRole.CheckStateRole:
            match Qt.CheckState(value):
                case Qt.CheckState.Checked:
                    value = True
                case Qt.CheckState.Unchecked:
                    value = False
                case other:
                    _logger.error(
                        'Invalid check state value %s for boolean property %s',
                        other.name,
                        prop.display_name,
                    )
                    return False

        if (prop.value_type in (int, float)) and not isinstance(value, prop.value_type):
            value = prop.value_type(value)

        if value == prop.value:
            return False

        self.__currently_setting.add(prop)
        try:
            prop.value = value
        except Exception:
            _logger.exception('Error while attempting to set property %s', prop)
            return False
        else:
            self._set_value_data(prop, item, role)
            return True
        finally:
            self.__currently_setting.remove(prop)
