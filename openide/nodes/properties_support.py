# Copyright (c) 2023 Contributors as noted in the AUTHORS file
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# spell-checker:words openide netbeans
# spell-checker:ignore objtype getset

from __future__ import annotations

# System imports
import logging
import typing
from abc import abstractmethod
from collections.abc import Callable, Sequence
from contextlib import contextmanager
from functools import partial
from itertools import islice, zip_longest
from types import UnionType
from typing import (
    TYPE_CHECKING,
    Any,
    Generic,
    Protocol,
    Self,
    TypeVar,
    Union,
    cast,
    get_args,
    get_origin,
    overload,
    override,
    runtime_checkable,
)

# Third-party imports
from listeners import ObservablePropertySupport, observable_property
from typing_extensions import Never

# Local imports
from .properties import IT, KT, VT, IndexedProperty, Property, PropertyListener, _NodeProperty

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from typing import Final, TypeAlias

    from listeners import Listener, Listeners, ListenersChangeEvent

__all__: Final = (
    'DescriptorProperty',
    'DescriptorProtocol',
    'GettableDescriptorProtocol',
    'GetterProtocol',
    'GetterSetterProperty',
    'IndexedGetterSetterDescriptorProperty',
    'IndexedGetterSetterProperty',
    'PropertySupport',
    'ReadOnlyProperty',
    'ReadWriteProperty',
    'SequenceDescriptorProperty',
    'SequenceGetterSetterProperty',
    'SettableDescriptorProtocol',
    'SetterProtocol',
    'WriteOnlyProperty',
)

_logger = logging.getLogger(__name__)


class PropertySupport(Property[VT], Generic[VT]):
    def __init__(
        self,
        system_name: str,
        value_type: type[VT],
        display_name: str | None = None,
        short_description: str | None = None,
        *,
        can_read: bool,
        can_write: bool,
    ) -> None:
        if (not can_read) and (not can_write):
            msg = 'A property should be at least either readable or writable'
            raise ValueError(msg)

        self.__can_read = can_read
        self.__can_write = can_write

        super().__init__(value_type)

        self.system_name = system_name
        self.display_name = display_name
        self.short_description = short_description

    @override  # Feature descriptor
    def __copy__(self) -> Self:
        new = type(self)(
            cast('str', self.system_name),
            self.value_type,
            self.display_name,
            self.short_description,
            can_read=self.can_read,
            can_write=self.can_write,
        )
        self.__copy_super__(new)
        return new

    @property
    @override  # Property
    def can_read(self) -> bool:
        return self.__can_read

    can_read.__doc__ = Property.can_read.__doc__

    @property
    @override  # Property
    def can_write(self) -> bool:
        return self.__can_write

    can_write.__doc__ = Property.can_write.__doc__


class ReadWriteProperty(PropertySupport[VT]):
    """A simple read/write property"""

    def __init__(
        self,
        system_name: str,
        value_type: type[VT],
        display_name: str | None = None,
        short_description: str | None = None,
    ) -> None:
        super().__init__(
            system_name,
            value_type,
            display_name,
            short_description,
            can_read=True,
            can_write=True,
        )


class ReadOnlyProperty(PropertySupport[VT]):
    """A simple read-only property"""

    def __init__(
        self,
        system_name: str,
        value_type: type[VT],
        display_name: str | None = None,
        short_description: str | None = None,
    ) -> None:
        super().__init__(
            system_name,
            value_type,
            display_name,
            short_description,
            can_read=True,
            can_write=False,
        )

    # Cannot reimplement a property setter without reimplementing its getter
    @property
    @abstractmethod
    @override  # Property
    def value(self) -> VT:
        """The value of this property."""
        raise NotImplementedError  # pragma: no cover

    @value.setter
    def value(self, value: VT) -> Never:
        msg = 'Property is not writable'
        raise AttributeError(msg)


class WriteOnlyProperty(PropertySupport[VT]):
    """A simple write-only property"""

    def __init__(
        self,
        system_name: str,
        value_type: type[VT],
        display_name: str | None = None,
        short_description: str | None = None,
    ) -> None:
        super().__init__(
            system_name,
            value_type,
            display_name,
            short_description,
            can_read=False,
            can_write=True,
        )

    @property
    @override  # Property
    def value(self) -> Never:
        """The value of this property."""
        msg = 'Property is not readable'
        raise AttributeError(msg)

    # If a property getter is reimplemented, its setter needs to be re-done as well
    @value.setter
    @abstractmethod
    def value(self, value: VT) -> None:
        raise NotImplementedError  # pragma: no cover


# TODO: NodeNameProperty

GetterProtocol: TypeAlias = Callable[[], VT]
SetterProtocol: TypeAlias = Callable[[VT], None]
DVT = TypeVar('DVT')


def _get_func_globals(obj: Callable[..., Any]) -> dict[str, Any]:
    """Returns the globals used to declare/build a function, taking care of
    adding the __type_params__ to it, in particular the one of an owner instance.

    When we try to get type hints on a function, if that function is a bound method
    on a class that uses generics parameters with the new syntax added in 3.12,
    those generic type params are not present in the globals that get_type_hints()
    can autodetect. And sadly, because the type params are on the enclosing class
    and not the method itself, get_type_hints() do not find them, and that result in NameError.

    So, just for that one case, we need to autodetect the globals ourself like
    get_type_hints() would do, and do the manipulation around type params that it does.
    This function does that, and its result is intended to be passed to get_type_hints()
    to give it an explicit pre-manipulated globals rather than let it do it.
    """

    # Extracted from typing.get_type_hints() code, focused only on the function case
    nsobj = obj
    while hasattr(nsobj, '__wrapped__'):
        nsobj = nsobj.__wrapped__
    globalns = dict(getattr(nsobj, '__globals__', {}))

    # Do the merging of type params. If it is a bound method, we fetch the type params
    # of the owner instance.
    type_params = list(getattr(obj, '__type_params__', ()))
    if owner := getattr(obj, '__self__', None):
        type_params += getattr(owner, '__type_params__', ())

    # Do the globals manipulations like typing.ForwardRef._evaluate() does.
    for param in type_params:
        param_name = param.__name__
        if param_name not in globalns:
            globalns[param_name] = param

    return globalns


def _get_return_type(func: Callable[..., Any] | None) -> type | None:
    if func is None:
        return None
    type_hints = typing.get_type_hints(func, _get_func_globals(func))
    return type_hints.get('return', None)


def _get_last_arg_type(func: Callable[..., Any] | None, n: int = 0) -> type | None:
    if func is None:
        return None
    type_hints = typing.get_type_hints(func, _get_func_globals(func))
    type_hints.pop('return', None)
    if not type_hints:
        return None
    return next(islice(reversed(type_hints.values()), n, n + 1))


class GetterSetterProperty(Property[VT]):
    class _ValueDescriptor(ObservablePropertySupport['GetterSetterProperty[DVT]', DVT]):
        __slots__ = ('__name__',)

        def __init__(self) -> None:
            super().__init__()
            self.__name__ = 'value'

        def __set_name__(self, owner: type[DVT], name: str) -> None:
            self.__name__ = name

        def __get__(
            self,
            instance: GetterSetterProperty[DVT] | None,
            owner: type[GetterSetterProperty[DVT]] | None = None,
            /,
        ) -> DVT | Self:
            if instance is None:
                return self
                # msg = 'Can only get on an instance'
                # raise AttributeError(msg)

            if (getter := instance._get) is None:
                msg = 'Property is not readable'
                raise AttributeError(msg)

            return getter()

        def __set__(self, instance: GetterSetterProperty[DVT], value: DVT, /) -> None:
            if (setter := instance._set) is None:
                msg = 'Property is not writable'
                raise AttributeError(msg)

            if observable := self.get_observable(instance):
                name = instance.system_name or self.__name__
                old_value = get() if (get := instance._get) is not None else None
                instance._firing = True
                try:
                    with observable.fire(instance, name, old_value, value):
                        setter(value)
                finally:
                    instance._firing = False

            else:
                instance._firing = True
                try:
                    setter(value)
                finally:
                    instance._firing = False

    @classmethod
    def _extract_generics_map(cls, instance: Any) -> tuple[dict[Any, Any], dict[Any, None]]:  # noqa: ANN401
        """Returns a mapping of generic types to the type they resolve too.

        The mapping is a direct association. Ie. you might just get another generic type
        instead of a concrete type. Use _resolve_generic() to do that resolution recursively.

        If the provided instance did not had all the generic types properly specified
        at instantiation, it will obviously not be possible to fully resolve it.
        In such case it will resolve (using _resolve_generic()) to the latest generic
        type it can.

        NB: This function actually return a second element in a tuple. This is because
        it is a recursive function, and it uses that second element to pass around
        the list of parameters of sub calls.
        Final users of this function may safely discard it.
        """

        # The principle of this function is to traverse the hierarchy of classes
        # of an instance to collect all the generic types it uses (ie. parameters),
        # and how they associate to other types (generic or concrete) along the way
        # (ie. args).

        # We traverse the hierarchy with a recursive DFS algo. That mean we collect
        # the generic types and their association from the bottom. And we resolve
        # them as we backtrack upwards.
        # Note that this hierarchy is organised such that the root, coming from
        # the instance, is actually of the final child class. Whereas the deepest
        # element in the hierarchy are of the most parent/base class. Hence why DFS
        # is used here, to actually resolve from the parents/bases to the child/leaves.

        # The logic for traversing the hierarchy is to look at attributes __orig_class__,
        # or __origin__, or __orig_bases__.
        # __orig_class__ is used when the type specialisation is given at instantiation
        # time (eg. MyClass[AType](...)). Since it pretty much repeats the hierarchy
        # found in __orig_bases__, we give it more priority because it actually contains
        # the __args__ information we are looking for in that case.

        # __orig_bases__ is a tuple of types (quite possibly GenericAlias themselves)
        # that basically map to the class own direct bases. We traverse them in order,
        # merging their generics_map together, and collecting their sub parameters
        # in sequence (order matters here, to be able to map these parameters to
        # given __args__).

        # If there are no __orig_class__ or __orig_bases__, we try to process __origin__.
        # Note that it was only experimentally seen that when there is an __origin__
        # there does not seem to be an __orig_class__ or __orig_bases__. But I have not
        # found an explicit specification making that a rule.
        # __origin__ is found when we are currently treating a GenericAlias. This is often
        # when __args__ are also specified, allowing us to do the mapping.
        # Though, sometimes, they just reference the __parameters__ themselves
        # (eg. when you have a "leaf" Generic[Type, ...] in a class bases).

        # If none of those are specified, then it is just a non-parametrised base type.

        if orig_class := getattr(instance, '__orig_class__', None):
            sub_generics_map, sub_parameters = cls._extract_generics_map(orig_class)
        elif orig_bases := getattr(instance, '__orig_bases__', None):
            sub_generics_map: dict[Any, Any] = {}
            sub_parameters: dict[Any, None] = {}
            for base in orig_bases:
                sub_sub_generics_map, sub_sub_parameters = cls._extract_generics_map(base)
                sub_generics_map |= sub_sub_generics_map
                sub_parameters |= sub_sub_parameters
        elif origin := getattr(instance, '__origin__', None):
            sub_generics_map, sub_parameters = cls._extract_generics_map(origin)
        else:
            sub_generics_map: dict[Any, Any] = {}
            sub_parameters: dict[Any, None] = {}

        # Now we are in the backtracking part of DFS algo.

        # We firstly initialise our own parameters with a collection from __parameters__.
        # We need it to be an insertion-ordered set-like sequence (because of the
        # merging done above in the case of __orig_bases__).
        # Therefore, we use a dictionary with None values.
        parameters: dict[Any, None] = dict.fromkeys(getattr(instance, '__parameters__', ()))

        # As for generics_map itself, we just initialise it as a copy of our own parameters
        # dict. And then, we simply merge the sub generics_map into ours
        generics_map: dict[Any, Any] = dict(parameters)
        generics_map |= sub_generics_map

        if args := getattr(instance, '__args__', None):
            # If we have __args__, this is when the mapping actually happens.
            # The logic is that __args__ maps one-to-one to the parameters we
            # collected from sub calls (ie. super in the class hierarchy).

            for arg, param in zip_longest(args, sub_parameters):
                if param is None:
                    # If we have more args than sub parameters, it's usually a case
                    # of encountering a Generic[Type, ...] in the bases declaration.
                    # In that case, the sub calls on __origin__ yield no sub parameters
                    # at all. So, we expect that these given args are our own parameters.
                    # We store them in the map as same key-value. They can later be
                    # specialised by an upward (ie. backtracking) call.
                    if arg not in parameters:
                        msg = (
                            f'While inspecting {instance!r}, which has {args=} and '
                            f'parameters={tuple(parameters)}, we expect {arg=} that '
                            'does not corresponds to any sub parameters '
                            f'(where sub_parameters={tuple(sub_parameters)}) to instead '
                            'be one of its own parameter'
                        )
                        raise TypeError(msg)

                    generics_map[arg] = arg

                elif arg is None:
                    # If we have more parameters than args, then I don't know what
                    # that case could be. Never encountered it, and does not make much sense?
                    msg = 'Unhandled case'
                    raise RuntimeError(msg)

                else:
                    # Most normal case, map a sub parameter to our given arg.
                    generics_map[param] = arg

        return generics_map, parameters

    @classmethod
    def _guess_getset_type(
        cls,
        getter: Callable[..., Any] | None,
        setter: Callable[..., None] | None,
        generics_map: dict[Any, Any] | None = None,
    ) -> type[Any] | None:
        """Given a getter or setter function, try to figure out the type of data they handle.

        If the type is a generic, we will try to resolve it with the provided mapping.
        """

        source = getter
        value_type = _get_return_type(source)
        if value_type is None:
            source = setter
            value_type = _get_last_arg_type(source)

        return cls._resolve_all_generics(value_type, generics_map)

    @staticmethod
    def _resolve_generic(type_: Any, generics_map: dict[Any, Any]) -> Any:  # noqa: ANN401
        """Given a map of generic types, recursively resolve how a particular
        generic type resolve to a possible concrete type."""

        result = type_
        while (result := generics_map.get(type_, result)) != type_:
            type_ = result
        return result

    @classmethod
    def _resolve_all_generics(
        cls,
        value_type: type[Any] | None,
        generics_map: dict[Any, Any] | None = None,
    ) -> type[Any] | None:

        # _logger.info(
        #     'For %s, got type %s, origin is %s, is union %s, is union type %s',
        #     getter,
        #     value_type,
        #     get_origin(value_type),
        #     get_origin(value_type) is Union,
        #     get_origin(value_type) is UnionType,
        # )

        generics_map = generics_map or {}
        if type(value_type) is TypeVar:
            # _logger.info('We have a TypeVar, extracting its actual value')
            return cls._resolve_generic(value_type, generics_map)

        elif get_origin(value_type) in (Union, UnionType):
            # In case of an Union, we try to resolve each element
            # for possible TypeVar, and reconstruct another Union out of it.
            # NB/Caveat: As of now, this is not recursive (ie. assume the
            # Union is actually flattened out, and does not contain more
            # complex types in it).

            args: list[Any] = []
            try:
                for arg in get_args(value_type):
                    if type(arg) is TypeVar:
                        # args.append(generics_map.get(arg.__name__, arg))
                        args.append(cls._resolve_generic(arg, generics_map))
                        # _logger.info(
                        #     'We have a TypeVar %s in a union, its actual value is %s',
                        #     arg,
                        #     args[-1],
                        # )
                    else:
                        args.append(arg)

                result = Union[*args]
                # _logger.info('Final Union value: %s', result)
                return result
            except:
                _logger.exception('Unexpected situation')
                raise

        else:
            # NB/Caveat: Not currently handling more complex cases like
            # collections with parametrised types.
            # _logger.info('Returning it as %s', value_type)
            return value_type

    def __init__(
        self,
        value_getter: GetterProtocol[VT] | None = None,
        value_setter: SetterProtocol[VT] | None = None,
        value_type: type[VT] | None = None,
        generics_map: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        if not value_getter and not value_setter:
            msg = 'Need to specify at least one of getter or setter'
            raise ValueError(msg)

        if (value_getter is not None) and (not callable(value_getter)):
            msg = 'Provided getter is not callable'
            raise TypeError(msg)

        if (value_setter is not None) and (not callable(value_setter)):
            msg = 'Provided setter is not callable'
            raise TypeError(msg)

        if value_type is None:
            if generics_map is None:
                # If the provided getter or setter are bound methods,
                # try to extract the generics map from their owner instance
                owner = getattr(value_getter, '__self__', None)
                owner = owner or getattr(value_setter, '__self__', None)
                if owner:
                    generics_map, _ = self._extract_generics_map(owner)

            value_type = self._guess_getset_type(value_getter, value_setter, generics_map)

        if value_type is None:
            msg = 'Value type is not provided, and it was not possible to guess it'
            raise ValueError(msg)

        self._get = value_getter
        self._set = value_setter
        self._firing = False

        super().__init__(value_type=value_type, **kwargs)

    @override  # Property
    def __copy_init_kwargs__(self) -> dict[str, Any]:
        kwargs = super().__copy_init_kwargs__()
        kwargs.update(
            dict(
                value_getter=self._get,
                value_setter=self._set,
            ),
        )
        return kwargs

    value = _ValueDescriptor[VT]()  # pyright: ignore[reportIncompatibleMethodOverride, reportAssignmentType]
    listeners = value.listeners_property()  # pyright: ignore[reportAssignmentType]
    _observable = value.observable_property()

    @property
    @override  # Property
    def can_read(self) -> bool:
        return self._get is not None

    can_read.__doc__ = Property.can_read.__doc__

    def force_no_getter(self) -> None:
        self._get = None

    @property
    @override  # Property
    def can_write(self) -> bool:
        return self._set is not None

    can_write.__doc__ = Property.can_write.__doc__

    def force_no_setter(self) -> None:
        self._set = None


T_contra = TypeVar('T_contra', contravariant=True)
GV_co = TypeVar('GV_co', covariant=True)
SV_contra = TypeVar('SV_contra', contravariant=True)


@runtime_checkable
class GettableDescriptorProtocol(Protocol[T_contra, GV_co]):
    @overload
    def __get__(self, instance: None, owner: type[T_contra], /) -> Self: ...
    @overload
    def __get__(self, instance: T_contra, owner: type[T_contra] | None, /) -> GV_co: ...


@runtime_checkable
class SettableDescriptorProtocol(Protocol[T_contra, SV_contra]):
    def __set__(self, instance: T_contra, value: SV_contra) -> None: ...


class DescriptorProtocol(
    GettableDescriptorProtocol[T_contra, GV_co],
    SettableDescriptorProtocol[T_contra, SV_contra],
    Protocol[T_contra, GV_co, SV_contra],
):
    pass


class _ClassWithSlot:
    __slots__ = ('a_slot',)

    def __init__(self, a_slot: Any) -> None:  # noqa: ANN401
        super().__init__()
        self.a_slot = a_slot


_function = type(Property.__init__)
# getset_descriptor is usually used for special attributes
# like __dict__ or __weakref__, which we probably don't want to include.
_getset_descriptor = type(Property.__weakref__)  # pyright: ignore[reportAttributeAccessIssue]
_member_descriptor = type(_ClassWithSlot.a_slot)
_filter_types = (
    _function,
    classmethod,
    staticmethod,
    _getset_descriptor,
    _member_descriptor,
)


class _DescriptorPropertyMixins(GetterSetterProperty[VT]):
    def __init__(  # noqa: C901, PLR0912
        self,
        *,
        instance: T_contra,
        descriptor: DescriptorProtocol[T_contra, VT, VT] | str,
        value_type: type[VT] | None = None,
        **kwargs: Any,
    ) -> None:
        descriptor_name = None
        if isinstance(descriptor, str):
            descriptor_name = descriptor
            for base in type(instance).__mro__:
                # We manually search across all base classes using vars because a simple getattr
                # Might return an unexpected value in case the descriptor is "non-cooperative"
                # and does not return itself when calling __get__(None, cls).
                if (descriptor := vars(base).get(descriptor_name, None)) is not None:
                    break
            else:
                msg = f"'{type(instance).__name__}' object has no attribute '{descriptor_name}'"
                raise AttributeError(msg)

        if not isinstance(descriptor, (GettableDescriptorProtocol, SettableDescriptorProtocol)):
            if descriptor_name is None:
                msg = (
                    'Provided descriptor is not a valid one (missing __get__ or __set__).'
                    f'{descriptor = }, {type(descriptor) =}'
                )
                raise TypeError(msg)

            msg = (
                f'Attribute {descriptor_name} on class {type(instance).__name__} '
                f'is not a valid descriptor (missing __get__ ({hasattr(descriptor, "__get__")}) or __set__ ({hasattr(descriptor, "__set__")})) {descriptor=} {instance=}'
            )
            raise TypeError(msg)

        getter = getattr(descriptor, '__get__', None)
        setter = getattr(descriptor, '__set__', None)
        if descriptor_name is None:
            descriptor_name = getattr(descriptor, '__name__', None)
        if isinstance(descriptor, property):
            if descriptor.fget is None:
                getter = None
            if descriptor.fset is None:
                setter = None

        if value_type is None:
            guess_type_getter = getter
            guess_type_setter = setter
            if isinstance(descriptor, property):
                guess_type_getter = descriptor.fget
                guess_type_setter = descriptor.fset

            generics_map, _ = self._extract_generics_map(instance)
            value_type = self._guess_getset_type(guess_type_getter, guess_type_setter, generics_map)

        if value_type is None:
            msg = 'Value type is not provided, and it was not possible to guess it'
            raise ValueError(msg)

        if getter is not None:
            getter = partial(getter, instance)
        if setter is not None:
            setter = partial(setter, instance)

        super().__init__(value_getter=getter, value_setter=setter, value_type=value_type, **kwargs)

        if descriptor_name is not None:
            self.system_name = descriptor_name

        if isinstance(descriptor, (observable_property, ObservablePropertySupport)):
            self.listeners.own_changes += self.__on_own_listeners_change

        # For copy
        self._instance = instance
        self._descriptor = descriptor

    @override  # GetterSetterProperty
    def __copy_init_kwargs__(self) -> dict[str, Any]:
        kwargs = super().__copy_init_kwargs__()
        kwargs.pop('value_getter', None)
        kwargs.pop('value_setter', None)
        kwargs.update(
            dict(
                instance=self._instance,
                descriptor=self._descriptor,
            ),
        )
        return kwargs

    @contextmanager
    def __on_own_listeners_change(
        self,
        listeners: Listeners[PropertyListener[T_contra, VT]],
        event: ListenersChangeEvent,
        listener: Listener[PropertyListener[T_contra, VT]] | None,
    ) -> Iterator[None]:
        if not listeners:
            self._descriptor.get_listeners(self._instance).add(self.__forward_event)  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType]

        yield

        if not listeners:
            self._descriptor.get_listeners(self._instance).remove(self.__forward_event)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]

    @contextmanager
    def __forward_event(
        self,
        owner: Any,  # noqa: ANN401
        attr_name: str,
        old_value: VT | None,
        new_value: VT,
    ) -> Iterator[None]:
        if self._firing:
            yield
            return

        if (observable := self._observable) is not None:
            with observable.fire(self, attr_name, old_value, new_value):
                yield
        else:
            yield


class DescriptorProperty(_DescriptorPropertyMixins[VT]):
    def __init__(
        self,
        instance: T_contra,
        descriptor: DescriptorProtocol[T_contra, VT, VT] | str,
        value_type: type[VT] | None = None,
    ) -> None:
        super().__init__(
            instance=instance,
            descriptor=descriptor,
            value_type=value_type,
        )

    @classmethod
    def all_properties(
        cls,
        instance: object,
        types: Mapping[str, type] | None = None,
        *,
        skip_errors: bool = True,
        filter: Callable[[type[Any], str | None], bool] | None = None,
    ) -> Iterator[tuple[type[Any], Iterator[tuple[str, DescriptorProperty[VT]]]]]:
        if types is None:
            types = {}

        def iterator_for_class(base: type[Any]) -> Iterator[tuple[str, DescriptorProperty[VT]]]:
            for name, attr in vars(base).items():
                if isinstance(attr, _filter_types):
                    continue
                if not isinstance(attr, (GettableDescriptorProtocol, SettableDescriptorProtocol)):
                    continue
                if filter and not filter(base, name):
                    continue
                # We can now assume it's a descriptor
                attr = cast('DescriptorProtocol[Any, VT, VT]', attr)

                value_type = types.get(name, None)
                try:
                    prop = cls(instance, attr, value_type)
                except Exception:
                    if skip_errors:
                        continue
                    raise

                prop.system_name = name
                if doc := getattr(attr, '__doc__', ''):
                    prop.short_description = doc.strip().splitlines()[0]
                if isinstance(attr, _NodeProperty):
                    attr._set_attributes(prop)

                yield name, prop

        for base in type(instance).__mro__:
            if base is object:
                # Avoid trying to get descriptors like __repr__ (which fails at guessing type)
                continue

            if filter and not filter(base, None):
                continue

            yield base, iterator_for_class(base)


IndexedGetterProtocol: TypeAlias = Callable[[KT], IT]
IndexedSetterProtocol: TypeAlias = Callable[[KT, IT], None]


class _IndexedGetterSetterPropertyMixins(IndexedProperty[VT, KT, IT]):
    @staticmethod
    def _guess_index_type(
        getter: Callable[..., Any] | None,
        setter: Callable[..., None] | None,
    ) -> type | None:
        index_type = _get_last_arg_type(getter)
        if index_type is None:
            index_type = _get_last_arg_type(setter, n=1)

        return index_type

    def __init__(
        self,
        indexed_getter: IndexedGetterProtocol[KT, IT] | None = None,
        indexed_setter: IndexedSetterProtocol[KT, IT] | None = None,
        index_type: type[KT] | None = None,
        item_type: type[IT] | None = None,
        generics_map: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        if not indexed_getter and not indexed_setter:
            msg = 'Need to specify at least one of indexed getter or setter'
            raise ValueError(msg)

        if (indexed_getter is not None) and (not callable(indexed_getter)):
            msg = 'Provided indexed getter is not callable'
            raise TypeError(msg)

        if (indexed_setter is not None) and (not callable(indexed_setter)):
            msg = 'Provided indexed setter is not callable'
            raise TypeError(msg)

        if index_type is None:
            index_type = self._guess_index_type(indexed_getter, indexed_setter)

        if index_type is None:
            msg = 'Index type is not provided, and it was not possible to guess it'
            raise ValueError(msg)

        if item_type is None:
            item_type = GetterSetterProperty._guess_getset_type(
                indexed_getter,
                indexed_setter,
                generics_map,
            )

        if item_type is None:
            msg = 'Item type is not provided, and it was not possible to guess it'
            raise ValueError(msg)

        self._indexed_getter = indexed_getter
        self._indexed_setter = indexed_setter

        super().__init__(
            index_type=index_type,
            item_type=item_type,
            **kwargs,
        )

    @override  # IndexedProperty
    def __copy_init_kwargs__(self) -> dict[str, Any]:
        kwargs = super().__copy_init_kwargs__()
        kwargs.update(
            dict(
                indexed_getter=self._indexed_getter,
                indexed_setter=self._indexed_setter,
            ),
        )
        return kwargs

    @override  # IndexedProperty
    def __getitem__(self, index: KT) -> IT:
        if self._indexed_getter is None:
            msg = 'Property is not readable by index'
            raise AttributeError(msg)

        return self._indexed_getter(index)

    __getitem__.__doc__ = IndexedProperty.__getitem__.__doc__  # pyright: ignore[reportUnknownMemberType]

    @override  # IndexedProperty
    def __setitem__(self, index: KT, value: IT) -> None:
        if self._indexed_setter is None:
            msg = 'Property is not writable by index'
            raise AttributeError(msg)

        return self._indexed_setter(index, value)

    __setitem__.__doc__ = IndexedProperty.__setitem__.__doc__  # pyright: ignore[reportUnknownMemberType]

    @property
    @override  # IndexedProperty
    def can_indexed_read(self) -> bool:
        return self._indexed_getter is not None

    can_indexed_read.__doc__ = IndexedProperty.can_indexed_read.__doc__

    @property
    @override  # IndexedProperty
    def can_indexed_write(self) -> bool:
        return self._indexed_setter is not None

    can_indexed_write.__doc__ = IndexedProperty.can_indexed_write.__doc__


class IndexedGetterSetterProperty(
    _IndexedGetterSetterPropertyMixins[VT, KT, IT],
    GetterSetterProperty[VT],
):
    def __init__(
        self,
        indexed_getter: IndexedGetterProtocol[KT, IT] | None = None,
        indexed_setter: IndexedSetterProtocol[KT, IT] | None = None,
        index_type: type[KT] | None = None,
        item_type: type[IT] | None = None,
        value_getter: GetterProtocol[VT] | None = None,
        value_setter: SetterProtocol[VT] | None = None,
        value_type: type[VT] | None = None,
    ) -> None:
        super().__init__(
            indexed_getter=indexed_getter,
            indexed_setter=indexed_setter,
            index_type=index_type,
            item_type=item_type,
            value_getter=value_getter,
            value_setter=value_setter,
            value_type=value_type,
        )


class IndexedGetterSetterDescriptorProperty(
    _IndexedGetterSetterPropertyMixins[VT, KT, IT],
    _DescriptorPropertyMixins[VT],
):
    def __init__(
        self,
        *,
        indexed_getter: IndexedGetterProtocol[KT, IT] | None = None,
        indexed_setter: IndexedSetterProtocol[KT, IT] | None = None,
        index_type: type[KT] | None = None,
        item_type: type[IT] | None = None,
        instance: T_contra,
        descriptor: DescriptorProtocol[T_contra, VT, VT] | str,
        value_type: type[VT] | None = None,
    ) -> None:
        super().__init__(
            indexed_getter=indexed_getter,
            indexed_setter=indexed_setter,
            index_type=index_type,
            item_type=item_type,
            instance=instance,
            descriptor=descriptor,
            value_type=value_type,
        )


class _SequencePropertyMixins(_IndexedGetterSetterPropertyMixins[VT, int, IT], Sequence[IT]):
    def __init__(
        self,
        *,
        sequence: Sequence[IT],
        item_type: type[IT] | None = None,
        **kwargs: Any,
    ) -> None:
        self._sequence = sequence

        # for attr in '__len__ __contains__ __iter__ __reversed__ index count'.split():
        #     setattr(self, attr, getattr(self._sequence, attr))

        super().__init__(
            indexed_getter=self._sequence.__getitem__,
            indexed_setter=None,
            index_type=int,
            item_type=item_type,
            **kwargs,
        )

    @override  # _IndexedGetterSetterPropertyMixins
    def __copy_init_kwargs__(self) -> dict[str, Any]:
        kwargs = super().__copy_init_kwargs__()
        kwargs.update(
            dict(
                sequence=self._sequence,
                item_type=self.item_type,
            ),
        )
        return kwargs

    @overload
    def __getitem__(self, index: int) -> IT: ...

    @overload
    def __getitem__(self, index: slice) -> Sequence[IT]: ...

    @override  # _IndexedGetterSetterPropertyMixins
    def __getitem__(self, index: int | slice) -> IT | Sequence[IT]:
        if self._indexed_getter is None:
            msg = 'Property is not readable by index'
            raise AttributeError(msg)

        return self._indexed_getter(index)

    # __getitem__.__doc__ = IndexedProperty.__getitem__.__doc__

    @override  # Collection
    def __len__(self) -> int:
        return self._sequence.__len__()

    @override  # Sequence
    def __contains__(self, item: Any) -> bool:
        return self._sequence.__contains__(item)

    @override  # Sequence
    def __iter__(self) -> Iterator[IT]:
        return self._sequence.__iter__()

    @override  # Sequence
    def __reversed__(self) -> Iterator[IT]:
        return self._sequence.__reversed__()

    @override  # Sequence
    def index(self, value: Any, *args: Any, **kwargs: Any) -> int:
        return self._sequence.index(value, *args, **kwargs)

    @override  # Sequence
    def count(self, value: Any) -> int:
        return self._sequence.count(value)


# TODO: Try to find a fix for the type error, later,
# once we have IndexedNode working to see what is needed
class SequenceGetterSetterProperty(_SequencePropertyMixins[VT, IT], GetterSetterProperty[VT]):
    def __init__(
        self,
        *,
        sequence: Sequence[IT],
        item_type: type[IT] | None = None,
        value_getter: GetterProtocol[VT] | None = None,
        value_setter: SetterProtocol[VT] | None = None,
        value_type: type[VT] | None = None,
    ) -> None:
        super().__init__(
            sequence=sequence,
            item_type=item_type,
            value_getter=value_getter,
            value_setter=value_setter,
            value_type=value_type,
        )


# TODO: Try to find a fix for the type error, later,
# once we have IndexedNode working to see what is needed
class SequenceDescriptorProperty(_SequencePropertyMixins[VT, IT], _DescriptorPropertyMixins[VT]):
    def __init__(
        self,
        *,
        sequence: Sequence[IT],
        item_type: type[IT] | None = None,
        instance: T_contra,
        descriptor: DescriptorProtocol[T_contra, VT, VT] | str,
        value_type: type[VT] | None = None,
    ) -> None:
        super().__init__(
            sequence=sequence,
            item_type=item_type,
            instance=instance,
            descriptor=descriptor,
            value_type=value_type,
        )
