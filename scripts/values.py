"""The values of some datatypes, as XML Schema 1.1 and RDF 1.2 define them. Standard library only.

A value is ('value', kind, ...). Two literals mean the same if their values are equal. Only the datatypes that the suites use
are here; another one is an error and not a guess.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import ClassVar
from xml.etree import ElementTree

from ntriples import RDF, XSD

WHOLE = {
    'integer': (None, None), 'nonNegativeInteger': (0, None), 'positiveInteger': (1, None),
    'nonPositiveInteger': (None, 0), 'negativeInteger': (None, -1), 'long': (-2**63, 2**63 - 1),
    'int': (-2**31, 2**31 - 1), 'short': (-2**15, 2**15 - 1), 'byte': (-128, 127),
    'unsignedLong': (0, 2**64 - 1), 'unsignedInt': (0, 2**32 - 1), 'unsignedShort': (0, 2**16 - 1), 'unsignedByte': (0, 255),
}
FLOATING = re.compile(r'[+-]?(\d+(\.\d*)?|\.\d+)([Ee][+-]?\d+)?')


class IllTyped(Exception):
    """The text of a literal does not fit its datatype."""


def _check(condition: object) -> None:
    if not condition:
        raise IllTyped


def _round(number: Fraction, bits: int, least: int, most: int) -> tuple[int, int] | None:
    """The nearest m * 2**e with |m| < 2**bits, ties to even m, as floatPtRound says. None is infinity."""
    if number == 0:
        return (0, 0)
    exponent = max(least, math.floor(math.log2(number.numerator) - math.log2(number.denominator)) - bits)
    while abs(number) / Fraction(2)**exponent >= 2**bits:
        exponent += 1
    whole = round(number / Fraction(2)**exponent)
    if abs(whole) == 2**bits:
        whole, exponent = whole // 2, exponent + 1
    while whole and whole % 2 == 0:
        whole, exponent = whole // 2, exponent + 1
    return None if abs(whole) * Fraction(2)**exponent >= Fraction(2)**(most + bits) else (whole, exponent)


def _floating(text: str, kind: str) -> tuple:
    if text in ('INF', '+INF', '-INF', 'NaN'):
        return ('value', kind, text.removeprefix('+'))
    _check(FLOATING.fullmatch(text))
    sizes = (24, -149, 104) if kind == 'float' else (53, -1074, 971)
    rounded = _round(Fraction(text), *sizes)
    sign = '-' if text.startswith('-') else ''
    if rounded is None:
        return ('value', kind, f'{sign}INF')
    return ('value', kind, f'{sign}0' if rounded[0] == 0 else rounded)


def _json(text: str) -> tuple:
    def pairs(items: list) -> tuple:
        names = [name for name, _ in items]
        _check(len(names) == len(set(names)))
        return ('object', frozenset((name, build(value)) for name, value in items))

    def build(value: object) -> tuple:
        match value:
            case tuple():
                return value
            case list():
                return ('array', *map(build, value))
            case str():
                return ('value', 'string', value)
            case _:
                return ('name', value)

    def number(source: str) -> tuple:
        return _floating(source, 'double')

    def refuse(_: str) -> None:
        raise IllTyped
    try:
        value = json.loads(text, object_pairs_hook=pairs, parse_int=number, parse_float=number, parse_constant=refuse)
    except json.JSONDecodeError:
        raise IllTyped from None
    built = build(value)
    return built if built[0] == 'value' else ('value', 'JSON', built)


def _xml(text: str) -> tuple:
    try:
        ElementTree.fromstring(f'<x>{text}</x>')
    except ElementTree.ParseError:
        raise IllTyped from None
    return ('value', 'XMLLiteral', text)


def _duration(text: str, name: str) -> tuple:
    sign, body = (-1, text[1:]) if text.startswith('-') else (1, text)
    if name == 'yearMonthDuration':
        match = re.fullmatch(r'P(?=.)(?:(\d+)Y)?(?:(\d+)M)?', body)
        _check(match)
        years, months = (int(part or 0) for part in match.groups())
        return ('value', 'duration', sign * (12 * years + months), Fraction(0))
    match = re.fullmatch(r'P(?=.)(?:(\d+)D)?(?:T(?=.)(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?', body)
    _check(match)
    days, hours, minutes, seconds = (Fraction(part or 0) for part in match.groups())
    return ('value', 'duration', 0, sign * (((days * 24 + hours) * 60 + minutes) * 60 + seconds))


def value(literal: tuple) -> tuple:
    """The value of a literal whose datatype is recognized."""
    _, text, datatype, language, direction = literal
    if language:
        # The tag in small letters, as the semantic conditions for literals say.
        return ('value', 'dirLangString' if direction else 'langString', text, language.lower(), direction)
    name = datatype.removeprefix(XSD)
    if name == 'string':
        return ('value', 'string', text)
    if name == 'boolean':
        _check(text in ('true', 'false', '1', '0'))
        return ('value', 'boolean', text in ('true', '1'))
    if name in WHOLE:
        _check(re.fullmatch(r'[+-]?[0-9]+', text))
        found = ('value', 'decimal', Fraction(int(text)))
        _check(Space.of(datatype).has(found))
        return found
    if name == 'decimal':
        _check(re.fullmatch(r'[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)', text))
        return ('value', 'decimal', Fraction(text))
    if name in ('float', 'double'):
        return _floating(text, name)
    if name in ('yearMonthDuration', 'dayTimeDuration'):
        return _duration(text, name)
    if datatype == RDF + 'JSON':
        return _json(text)
    if datatype == RDF + 'XMLLiteral':
        return _xml(text)
    raise NotImplementedError(f'the values of {datatype}')


@dataclass(frozen=True)
class Space:
    """The values of a datatype, or what two of them share."""
    kind: str
    # Only for numbers: whether they are whole, and the limits.
    whole: bool = False
    low: int | None = None
    high: int | None = None
    # Only for durations: whether there can be months, and seconds.
    months: bool = True
    seconds: bool = True

    # The strings and the doubles are values of rdf:JSON too.
    IN_JSON: ClassVar[frozenset[str]] = frozenset({'JSON', 'string', 'double'})

    @classmethod
    def of(cls, datatype: str) -> Space:
        name = datatype.removeprefix(XSD).removeprefix(RDF)
        if name in WHOLE:
            return cls('decimal', True, *WHOLE[name])
        if name == 'yearMonthDuration':
            return cls('duration', seconds=False)
        if name == 'dayTimeDuration':
            return cls('duration', months=False)
        if name in ('string', 'boolean', 'decimal', 'float', 'double', 'langString', 'dirLangString', 'XMLLiteral', 'JSON'):
            return cls(name)
        raise NotImplementedError(f'the value space of {datatype}')

    def has(self, found: tuple) -> bool:
        if self.kind == 'JSON':
            return found[1] in self.IN_JSON
        if found[1] != self.kind:
            return False
        if self.kind == 'duration':
            return (self.months or found[2] == 0) and (self.seconds or found[3] == 0)
        if self.kind != 'decimal':
            return True
        number = found[2]
        return (not self.whole or number.denominator == 1) and (self.low is None or number >= self.low) \
            and (self.high is None or number <= self.high)

    def shared(self, other: Space) -> Space | None:
        """What both have, or None if that is nothing."""
        kinds = {self.kind, other.kind}
        if kinds == {'JSON', 'boolean'}:
            raise NotImplementedError('whether true in JSON is the true of xsd:boolean')
        if 'JSON' in kinds and kinds <= self.IN_JSON:
            return other if self.kind == 'JSON' else self
        if self.kind != other.kind:
            return None
        lows = [low for low in (self.low, other.low) if low is not None]
        highs = [high for high in (self.high, other.high) if high is not None]
        low, high = max(lows, default=None), min(highs, default=None)
        if low is not None and high is not None and low > high:
            return None
        return Space(self.kind, self.whole or other.whole, low, high, self.months and other.months,
                     self.seconds and other.seconds)

    def within(self, other: Space) -> bool:
        return self.shared(other) == self

    def pieces(self, other: Space) -> list[Space]:
        """Whole numbers, cut at the limits of another datatype. Something else stays in one piece."""
        if not self.whole or self.kind != other.kind or (inside := self.shared(other)) is None:
            return [self]
        pieces = [inside]
        if inside.low != self.low:
            pieces.append(replace(self, high=inside.low - 1))
        if inside.high != self.high:
            pieces.append(replace(self, low=inside.high + 1))
        return pieces

    def few(self) -> list[tuple] | None:
        """All values, if there are at most four."""
        if self.kind == 'boolean':
            return [('value', 'boolean', False), ('value', 'boolean', True)]
        if self.kind == 'duration' and not self.months and not self.seconds:
            return [('value', 'duration', 0, Fraction(0))]
        if self.whole and self.low is not None and self.high is not None and self.high - self.low < 4:
            return [('value', 'decimal', Fraction(n)) for n in range(self.low, self.high + 1)]
        return None
