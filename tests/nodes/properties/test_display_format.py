# Copyright (c) 2025 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:enableCompoundWords
# spell-checker:words
# spell-checker:ignore

from __future__ import annotations

# System imports
import logging
from typing import Any, TypeVar

# Third-party imports
import pytest

from openide.nodes import Property, PropertySupport

# Local imports

VT = TypeVar('VT')

logging.basicConfig(level=logging.INFO)
logging.getLogger().setLevel(logging.INFO)
_logger = logging.getLogger(__name__)


class FixedProperty(PropertySupport[VT]):
    def __init__(self, value: VT, **kwargs: Any) -> None:
        super().__init__(
            system_name=f'FixedProperty[{value!s}]',
            value_type=type(value),
            can_read=True,
            can_write=False,
            **kwargs,
        )
        self.__value = value

    @property
    def value(self) -> VT:
        return self.__value

    @value.setter
    def value(self, value: VT) -> None:
        msg = 'Property is not writable'
        raise AttributeError(msg)


@pytest.mark.parametrize(
    ('prop', 'expected'),
    [
        (FixedProperty('hello'), 'hello'),
        (FixedProperty(12), '12'),
        (FixedProperty(12.42), '12.42'),
        (FixedProperty(False), 'False'),  # noqa: FBT003
        (FixedProperty(True), 'True'),  # noqa: FBT003
        (FixedProperty((1, 2, 3)), '(1, 2, 3)'),
        (FixedProperty([1, 2, 3]), '[1, 2, 3]'),
        (FixedProperty({1, 2, 3}), '{1, 2, 3}'),
        (FixedProperty({1: 1, 2: 2, 3: 3}), '{1: 1, 2: 2, 3: 3}'),
    ],
)
def test_property_default_format(prop: Property[Any], expected: str) -> None:
    assert prop.display_value == expected


@pytest.mark.parametrize(
    ('prop', 'format', 'expected'),
    [
        (FixedProperty('hello'), '{self.value!r}', "'hello'"),
        (FixedProperty('hello'), '{self.value!s:^7}', ' hello '),
        (FixedProperty('hello'), '{self.value} [{self.value_type.__name__}]', 'hello [str]'),
        (FixedProperty(12), '{self.value!r}', '12'),
        (FixedProperty(12), '{self.value} V', '12 V'),
        (FixedProperty(12), '{self.value} [{self.value_type.__name__}]', '12 [int]'),
        (FixedProperty(12.42), '{self.value!r}', '12.42'),
        (FixedProperty(12.42), '{self.value} A', '12.42 A'),
        (FixedProperty(12.42), '{self.value} [{self.value_type.__name__}]', '12.42 [float]'),
        (FixedProperty(False), '{self.value!r}', 'False'),  # noqa: FBT003
        (FixedProperty(False), '{self.value} [{self.value_type.__name__}]', 'False [bool]'),  # noqa: FBT003
        (FixedProperty(True), '{self.value!r}', 'True'),  # noqa: FBT003
        (FixedProperty(True), '{self.value} [{self.value_type.__name__}]', 'True [bool]'),  # noqa: FBT003
        (FixedProperty((1, 2, 3)), '{self.value!r}', '(1, 2, 3)'),
        (FixedProperty((1, 2, 3)), '{self.value[1]} V', '2 V'),
        (
            FixedProperty((1, 2, 3)),
            '{self.value} [{self.value_type.__name__}]',
            '(1, 2, 3) [tuple]',
        ),
        (FixedProperty([1, 2, 3]), '{self.value!r}', '[1, 2, 3]'),
        (FixedProperty([1, 2, 3]), '{self.value[1]} V', '2 V'),
        (FixedProperty([1, 2, 3]), '{self.value} [{self.value_type.__name__}]', '[1, 2, 3] [list]'),
        (FixedProperty({1, 2, 3}), '{self.value!r}', '{1, 2, 3}'),
        (FixedProperty({1, 2, 3}), '{self.value} [{self.value_type.__name__}]', '{1, 2, 3} [set]'),
        (FixedProperty({1: 1, 2: 2, 3: 3}), '{self.value!r}', '{1: 1, 2: 2, 3: 3}'),
        (FixedProperty({1: 1, 2: 2, 3: 3}), '{self.value[1]} V', '1 V'),
        (
            FixedProperty({1: 1, 2: 2, 3: 3}),
            '{self.value} [{self.value_type.__name__}]',
            '{1: 1, 2: 2, 3: 3} [dict]',
        ),
    ],
)
def test_property_custom_format(prop: Property[Any], format: str, expected: str) -> None:
    prop.display_format = format
    assert prop.display_value == expected
