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

import logging

# System imports
from typing import TYPE_CHECKING, TypedDict, override

# Third-party imports
from PySide6.QtCore import QRegularExpression, Qt
from PySide6.QtGui import QRegularExpressionValidator, QValidator
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QLineEdit, QSpinBox, QStyledItemDelegate

# Local imports
from .sheet_model import PropertyRole

if TYPE_CHECKING:
    from collections.abc import Callable
    from enum import Enum
    from typing import Final, Literal

    from PySide6.QtCore import QAbstractItemModel, QModelIndex, QObject, QPersistentModelIndex
    from PySide6.QtWidgets import QStyleOptionViewItem, QWidget


__all__: Final = (
    'PropertyValueDelegate',
    'TypeInfo',
)

_logger = logging.getLogger(__name__)


class TypeInfo(TypedDict):
    is_nullable: bool
    is_enum: Literal[False] | type[Enum]


class _CustomValidator(QValidator):
    def __init__(
        self,
        callback: Callable[[str, int], Literal[0, 1, 2]],
        /,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._callback = callback

    @override
    def validate(self, input: str, pos: int) -> QValidator.State:
        return QValidator.State(self._callback(input, pos))


class PropertyValueDelegate(QStyledItemDelegate):
    @override
    def createEditor(
        self,
        parent: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QWidget | None:
        assert index.column() == 1, (
            f'Requested index is not for column 1, but {index.column()} instead'
        )

        if enum_class := PropertyRole.PropEnumClass.data(index):
            editor = QComboBox(parent)

            if PropertyRole.PropIsNullable.data(index):
                editor.addItem('', None)
            for value in enum_class:
                editor.addItem(value.name, value)

            return editor

        elif index.flags() & Qt.ItemFlag.ItemIsUserCheckable:
            # By default it would create a line edit for a checkable item.
            # Which would happen if user miss-click the "view" checkbox just by
            # a tiny bit, and that's annoying. So, in case of checkable item, we
            # just deny it any editor. Which is fine because the "view" checkbox
            # is still changeable itself.
            return None

        else:
            return super().createEditor(parent, option, index)

    @override
    def setEditorData(self, editor: QWidget, index: QModelIndex | QPersistentModelIndex) -> None:
        if isinstance(editor, QComboBox):
            value = index.data(Qt.ItemDataRole.DisplayRole)
            prop = PropertyRole.PropertyObject.data(index)
            ix = editor.findText(value)
            if ix >= 0:
                editor.setCurrentIndex(ix)
        else:
            super().setEditorData(editor, index)

            if isinstance(editor, (QSpinBox, QDoubleSpinBox)):
                prop = PropertyRole.PropertyObject.data(index)
                if (minimum := prop.min) is not None:
                    editor.setMinimum(minimum)
                if (maximum := prop.max) is not None:
                    editor.setMaximum(maximum)

            elif isinstance(editor, QLineEdit):
                if editor.validator():
                    # Don't overwrite custom validator already set
                    return

                prop = PropertyRole.PropertyObject.data(index)
                if validate_re := prop.get_value('input_validate_re'):
                    re_expr = QRegularExpression(validate_re)
                    validator_re = QRegularExpressionValidator(re_expr)
                    editor.setValidator(validator_re)

                elif validate_cb := prop.get_value('input_validate_cb'):
                    validator = _CustomValidator(validate_cb, parent=editor)
                    editor.setValidator(validator)

    @override
    def setModelData(
        self,
        editor: QWidget,
        model: QAbstractItemModel,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        if isinstance(editor, QComboBox):
            value = editor.itemData(editor.currentIndex())
            model.setData(index, value, Qt.ItemDataRole.EditRole)
        else:
            super().setModelData(editor, model, index)

    @override
    def updateEditorGeometry(
        self,
        editor: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        editor.setGeometry(option.rect)
