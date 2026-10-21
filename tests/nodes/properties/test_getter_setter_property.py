# Copyright (c) 2023 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:words openide netbeans
# spell-checker:ignore

from __future__ import annotations

# System imports
from enum import IntEnum
import sys
from copy import copy
from typing import Any, Generic, TypeAlias, TypeVar, get_type_hints

# Third-party imports
import pytest

# Local imports
from openide.nodes import GetterSetterProperty


class RWMethods:
    def __init__(self) -> None:
        super().__init__()

        self.__attr = 0

    def get_attr(self) -> int:
        return self.__attr

    def set_attr(self, value: int) -> None:
        self.__attr = value

    not_a_method = 45


def test_read_write() -> None:
    called: dict[str, Any] = {}

    def listener(
        source: GetterSetterProperty[int],
        name: str,
        old_value: int | None,
        new_value: int,
    ) -> None:
        nonlocal called
        print(f'listener called: {source=}, {name=}, {old_value=}, {new_value=}')
        called |= dict(source=source, name=name, old_value=old_value, new_value=new_value)

    rw = RWMethods()

    def check(prop: GetterSetterProperty[int], init_value: int, set_value: int) -> None:
        assert prop.value_type is int
        assert prop.can_read is True
        assert prop.can_write is True

        assert prop.value == init_value
        assert rw.get_attr() == init_value
        assert not called

        prop.value = set_value
        assert prop.value == set_value
        assert rw.get_attr() == set_value
        assert called
        assert called == dict(source=prop, name='value', old_value=init_value, new_value=set_value)

    prop = GetterSetterProperty(rw.get_attr, rw.set_attr)
    prop.listeners += listener
    check(prop, 0, 12)
    called.clear()

    cloned_prop = copy(prop)
    cloned_prop.listeners += listener
    check(cloned_prop, 12, 24)
    called.clear()
    check(prop, 24, 36)


class ROMethods:
    def __init__(self, value: int) -> None:
        super().__init__()

        self.__attr = value

    def get_attr(self) -> int:
        return self.__attr

    def set_attr(self, value: int) -> None:
        self.__attr = value


def test_read_only() -> None:
    ro = ROMethods(72)

    def check(prop: GetterSetterProperty[int], init_value: int) -> None:
        assert prop.value_type is int
        assert prop.can_read is True
        assert prop.can_write is False

        assert prop.value == init_value

        with pytest.raises(AttributeError):
            prop.value = 12

    prop = GetterSetterProperty(ro.get_attr)
    check(prop, 72)

    cloned_prop = copy(prop)
    check(cloned_prop, 72)

    ro.set_attr(46)
    check(prop, 46)
    check(cloned_prop, 46)


def test_write_only() -> None:
    called: dict[str, Any] = {}

    def listener(
        source: GetterSetterProperty[int],
        name: str,
        old_value: int | None,
        new_value: int,
    ) -> None:
        nonlocal called
        print(f'listener called: {source=}, {name=}, {old_value=}, {new_value=}')
        called |= dict(source=source, name=name, old_value=old_value, new_value=new_value)

    wo = RWMethods()

    def check(prop: GetterSetterProperty[int], init_value: int, set_value: int) -> None:
        assert prop.value_type is int
        assert prop.can_read is False
        assert prop.can_write is True

        assert wo.get_attr() == init_value
        assert not called

        prop.value = set_value
        assert wo.get_attr() == set_value
        assert called
        assert called == dict(source=prop, name='value', old_value=None, new_value=set_value)

        with pytest.raises(AttributeError):
            _ = prop.value

    prop = GetterSetterProperty[int](None, wo.set_attr)
    prop.listeners += listener
    check(prop, 0, 27)
    called.clear()

    cloned_prop = copy(prop)
    cloned_prop.listeners += listener
    check(cloned_prop, 27, 54)
    called.clear()
    check(prop, 54, 81)


def test_not_method() -> None:
    rw = RWMethods()

    with pytest.raises(TypeError):
        GetterSetterProperty(rw.not_a_method)  # pyright: ignore[reportArgumentType]

    with pytest.raises(TypeError):
        GetterSetterProperty(None, rw.not_a_method)  # pyright: ignore[reportArgumentType]


def test_no_getter_and_setter() -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        GetterSetterProperty()


class NoTypeGetter:
    def __init__(self, value: int) -> None:
        super().__init__()

        self.__attr = value

    def get_attr(self):  # noqa: ANN201
        return self.__attr

    def set_attr(self, value: int) -> None:
        self.__attr = value


def test_no_type_hint() -> None:
    ro = NoTypeGetter(83)

    with pytest.raises(ValueError):  # noqa: PT011
        GetterSetterProperty(ro.get_attr)

    def check(prop: GetterSetterProperty[int], init_value: int) -> None:
        assert prop.value_type is int
        assert prop.can_read is True
        assert prop.can_write is False

        assert prop.value == init_value

        with pytest.raises(AttributeError):
            prop.value = 12

    prop = GetterSetterProperty(ro.get_attr, value_type=int)
    check(prop, 83)

    cloned_prop = copy(prop)
    check(cloned_prop, 83)

    ro.set_attr(41)
    check(prop, 41)
    check(cloned_prop, 41)


# Testing it can also handles generic types, by detecting them and resolving their association
# to whatever concrete type (if any) it is being parametrised with.


T = TypeVar('T')


class ParametrisedType(Generic[T]):
    def __init__(self, init: T) -> None:
        super().__init__()

        self.__attr = init

    def get_attr(self) -> T:
        return self.__attr

    def set_attr(self, value: T) -> None:
        self.__attr = value


class ParametrisedTypeInt1Level(ParametrisedType[int]):
    pass


class ParametrisedTypeIntermediate(ParametrisedType[T]):
    pass


class ParametrisedTypeInt2Levels(ParametrisedTypeIntermediate[int]):
    pass


ParametrisedTypeAliasInt: TypeAlias = ParametrisedType[int]


class AnIntEnum(IntEnum):
    A = 0


class ParametrisedTypeIntEnum1Level(ParametrisedType[AnIntEnum]):
    pass


class ParametrisedTypeIntEnum2Levels(ParametrisedTypeIntermediate[AnIntEnum]):
    pass


ParametrisedTypeAliasIntEnum: TypeAlias = ParametrisedType[AnIntEnum]


class ParametrisedTypeOptionalIntEnum1Level(ParametrisedType[AnIntEnum | None]):
    pass


class ParametrisedTypeOptionalIntEnum2Levels(ParametrisedTypeIntermediate[AnIntEnum | None]):
    pass


ParametrisedTypeAliasOptionalIntEnum: TypeAlias = ParametrisedType[AnIntEnum | None]


FIXTURE_PARAMETRISED_TYPE = [
    # int
    (ParametrisedTypeInt1Level(83), int),
    (ParametrisedTypeInt2Levels(83), int),
    (ParametrisedTypeAliasInt(83), int),
    (ParametrisedType[int](83), int),
    (ParametrisedTypeIntermediate[int](83), int),
    # AnIntEnum
    (ParametrisedTypeIntEnum1Level(AnIntEnum.A), AnIntEnum),
    (ParametrisedTypeIntEnum2Levels(AnIntEnum.A), AnIntEnum),
    (ParametrisedTypeAliasIntEnum(AnIntEnum.A), AnIntEnum),
    (ParametrisedType[AnIntEnum](AnIntEnum.A), AnIntEnum),
    (ParametrisedTypeIntermediate[AnIntEnum](AnIntEnum.A), AnIntEnum),
    # AnIntEnum | None
    (ParametrisedTypeOptionalIntEnum1Level(AnIntEnum.A), AnIntEnum | None),
    (ParametrisedTypeOptionalIntEnum2Levels(AnIntEnum.A), AnIntEnum | None),
    (ParametrisedTypeAliasOptionalIntEnum(AnIntEnum.A), AnIntEnum | None),
    (ParametrisedType[AnIntEnum | None](AnIntEnum.A), AnIntEnum | None),
    (ParametrisedTypeIntermediate[AnIntEnum | None](AnIntEnum.A), AnIntEnum | None),
]


if sys.version_info >= (3, 12):
    # The new generics syntax introduce enough discrepancies in how it works internally,
    # and special treatments for us that it warrants having dedicated tests for it.

    class ParametrisedTypeNewSyntax[T2]:
        def __init__(self, init: T2) -> None:
            super().__init__()

            self.__attr = init

        def get_attr(self) -> T2:
            return self.__attr

        def set_attr(self, value: T2) -> None:
            self.__attr = value

    class ParametrisedTypeNewSyntaxInt1Level(ParametrisedTypeNewSyntax[int]):
        pass

    class ParametrisedTypeNewSyntaxIntermediate[T2](ParametrisedTypeNewSyntax[T2]):
        pass

    class ParametrisedTypeNewSyntaxInt2Levels(ParametrisedTypeNewSyntaxIntermediate[int]):
        pass

    ParametrisedTypeNewSyntaxAliasInt: TypeAlias = ParametrisedTypeNewSyntax[int]

    class ParametrisedTypeNewSyntaxIntEnum1Level(ParametrisedTypeNewSyntax[AnIntEnum]):
        pass

    class ParametrisedTypeNewSyntaxIntEnum2Levels(ParametrisedTypeNewSyntaxIntermediate[AnIntEnum]):
        pass

    ParametrisedTypeNewSyntaxAliasIntEnum: TypeAlias = ParametrisedTypeNewSyntax[AnIntEnum]

    class ParametrisedTypeNewSyntaxOptionalIntEnum1Level(
        ParametrisedTypeNewSyntax[AnIntEnum | None],
    ):
        pass

    class ParametrisedTypeNewSyntaxOptionalIntEnum2Levels(
        ParametrisedTypeNewSyntaxIntermediate[AnIntEnum | None],
    ):
        pass

    ParametrisedTypeNewSyntaxAliasOptionalIntEnum: TypeAlias = ParametrisedTypeNewSyntax[
        AnIntEnum | None
    ]

    FIXTURE_PARAMETRISED_TYPE += [  # pyright: ignore[reportConstantRedefinition]
        # Int
        (ParametrisedTypeNewSyntaxInt1Level(83), int),
        (ParametrisedTypeNewSyntaxInt2Levels(83), int),
        (ParametrisedTypeNewSyntaxAliasInt(83), int),
        (ParametrisedTypeNewSyntax[int](83), int),
        (ParametrisedTypeNewSyntaxIntermediate[int](83), int),
        # AnIntEnum
        (ParametrisedTypeNewSyntaxIntEnum1Level(AnIntEnum.A), AnIntEnum),
        (ParametrisedTypeNewSyntaxIntEnum2Levels(AnIntEnum.A), AnIntEnum),
        (ParametrisedTypeNewSyntaxAliasIntEnum(AnIntEnum.A), AnIntEnum),
        (ParametrisedTypeNewSyntax[AnIntEnum](AnIntEnum.A), AnIntEnum),
        (ParametrisedTypeNewSyntaxIntermediate[AnIntEnum](AnIntEnum.A), AnIntEnum),
        # AnIntEnum | None
        (ParametrisedTypeNewSyntaxOptionalIntEnum1Level(AnIntEnum.A), AnIntEnum | None),
        (ParametrisedTypeNewSyntaxOptionalIntEnum2Levels(AnIntEnum.A), AnIntEnum | None),
        (ParametrisedTypeNewSyntaxAliasOptionalIntEnum(AnIntEnum.A), AnIntEnum | None),
        (ParametrisedTypeNewSyntax[AnIntEnum | None](AnIntEnum.A), AnIntEnum | None),
        (ParametrisedTypeNewSyntaxIntermediate[AnIntEnum | None](AnIntEnum.A), AnIntEnum | None),
    ]


@pytest.mark.parametrize(('obj', 'expected_type'), FIXTURE_PARAMETRISED_TYPE)
def test_detect_parametrised(obj: ParametrisedType[Any], expected_type: type[Any]) -> None:
    prop = GetterSetterProperty(obj.get_attr)
    assert prop.value_type == expected_type
