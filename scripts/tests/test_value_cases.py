"""The cases about the values of literals, checked in two more ways.

`Python` compares the values with what the standard library of Python makes of them. That is a second way to find the answers, apart
from `scripts/values.py`. `Mistakes` builds a mistake that a product can make into the proof, and shows that a case finds it.
"""
import base64
import json
import struct
import sys
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from xml.dom import minidom

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import semantics  # noqa: E402
import values  # noqa: E402
from check_results import OURS, Case, settings  # noqa: E402
from ntriples import RDF, XSD  # noqa: E402
from semantics import Closure, Step, follows  # noqa: E402
from suite_files import SUITES  # noqa: E402
from values import CHARACTERS, IllTyped, Space  # noqa: E402

RECORDS = {record['id']: record for record in json.loads((SUITES / OURS / 'index.json').read_text(encoding='utf-8'))['cases']}
value, space_of = values.value, Space.of


def main_check(case: str) -> tuple[Case, dict]:
    """The first check of a case, which is not the one that asks for a contradiction in the premise of a goal."""
    record = RECORDS[case]
    return Case(OURS, record, {}), next(check for check in record['checks'] if 'goal' in check or len(record['checks']) == 1)


def answers(case: str) -> list[bool]:
    """Whether the proof still gives the expected answer, for each version of RDF."""
    found, check = main_check(case)
    premise, goal = found.facts[check['premise']], found.facts[check['goal']] if 'goal' in check else None
    expected = check['kind'] in ('entails', 'inconsistent')
    return [follows(premise, goal, setting, Step.CASES) == expected
            for setting in settings(check['semantics'], check['recognized_datatypes'] or [])]


def moment(text: str) -> tuple:
    """Python compares the moments only, so the offset is beside it."""
    end = text.replace('T24:00:00', 'T00:00:00')
    found = datetime.fromisoformat(end) + timedelta(days=end != text)
    return found.replace(tzinfo=None), found.utcoffset()


def single(text: str) -> bytes:
    """The nearest of the three floats around the number, found with exact numbers."""
    middle, = struct.unpack('>i', struct.pack('>f', float(text)))
    near = [struct.pack('>i', middle + step) for step in (-1, 0, 1)]
    return min(near, key=lambda one: abs(Fraction(struct.unpack('>f', one)[0]) - Fraction(text)))


def xml(text: str) -> tuple:
    def inside(node) -> tuple:
        return node.nodeName, node.nodeValue, sorted((node.attributes or {}).items()), [inside(child) for child in node.childNodes]
    return inside(minidom.parseString(f'<x>{text}</x>').documentElement)


class Python(unittest.TestCase):
    """The answers, as Python's own types give them."""
    READERS = {
        'hexBinary': bytes.fromhex, 'base64Binary': lambda text: base64.b64decode(text.replace(' ', ''), validate=True),
        'dateTime': moment, 'float': single, 'double': lambda text: struct.pack('>d', float(text)), 'XMLLiteral': xml,
        'boolean': {'1': True, 'true': True, '0': False, 'false': False}.__getitem__,
    }

    def test_the_same_answers(self):
        seen = set()
        for case in RECORDS:
            if not case.startswith('value-'):
                continue
            found, check = main_check(case)
            literals = [{fact[2] for fact in found.facts[check[name]] if fact[2][0] == 'literal'} for name in ('premise', 'goal') if name in check]
            if [len(some) for some in literals] != [1, 1]:
                continue
            (one,), (two,) = literals
            datatype = one[2].removeprefix(XSD).removeprefix(RDF)
            if one[2] != two[2] or datatype not in self.READERS:
                continue
            read = self.READERS[datatype]
            with self.subTest(case):
                self.assertEqual(read(one[1]) == read(two[1]), check['kind'] == 'entails')
                seen.add(case)
        self.assertLessEqual({
            'value-true-and-1', 'value-hex-capitals', 'value-base64-with-a-space', 'value-time-zone-zero', 'value-end-of-the-day',
            'value-other-time-zone', 'value-without-time-zone', 'value-float-rounded-once', 'value-xml-attributes'}, seen)

    def test_infinity_has_a_sign(self):
        self.assertEqual(float('-1E400'), float('-INF'))

    def test_some_number_is_in_both_datatypes_or_none_is(self):
        self.assertTrue(set(range(-128, 128)) & set(range(256)))
        self.assertFalse([number for number in range(-300, 300) if number < 0 <= number])


def texts(literal: tuple, version: str = '1.2') -> tuple:
    value(literal, version)
    return ('value', literal[2], literal[1])


def changed(datatype: str, change):
    """Another reading of the values of one datatype."""
    def wrong(literal: tuple, version: str = '1.2') -> tuple:
        found = value(literal, version)
        return change(literal, found) if literal[2].endswith(f'#{datatype}') else found
    return wrong


def nan_is_never_the_same(literal: tuple, version: str = '1.2') -> tuple:
    found = value(literal, version)
    return ('value', 'double', object()) if found[2:] == ('NaN',) else found


def by_way_of_double(literal: tuple, found: tuple) -> tuple:
    return value(('literal', str(Decimal(float(literal[1]))), *literal[2:]))


def spaces(change: dict[str, Space]):
    return staticmethod(lambda datatype: change.get(datatype.removeprefix(XSD)) or space_of(datatype))


class Mistakes(unittest.TestCase):
    """Each mistake must change the answer of the cases that are for it."""

    def finds(self, cases: str, *changes) -> None:
        names = cases.split()
        for case in names:
            self.assertTrue(all(answers(case)), f'{case} without the mistake')
        for change in changes:
            change.start()
        try:
            for case in names:
                with self.subTest(case):
                    self.assertFalse(any(answers(case)))
        finally:
            for change in changes:
                change.stop()

    def reads(self, cases: str, wrong) -> None:
        self.finds(cases, patch.object(semantics, 'value', wrong))

    def test_it_compares_texts(self):
        self.reads('value-true-and-1 value-hex-capitals value-base64-with-a-space value-token-is-a-text value-year-is-12-months '
                   'value-day-is-24-hours value-time-zone-zero value-end-of-the-day value-too-far-below-zero value-float-rounded-once '
                   'value-xml-attributes', texts)

    def test_bytes_are_bytes_in_each_datatype(self):
        self.reads('value-hex-is-no-base64', changed('hexBinary', lambda _, found: ('value', 'base64Binary', found[2])))

    def test_an_address_is_a_text(self):
        self.reads('value-address-is-no-text', changed('anyURI', lambda _, found: ('value', 'string', found[2])))

    def test_a_month_has_30_days(self):
        self.reads('value-month-is-not-30-days',
                   changed('duration', lambda _, found: ('value', 'duration', 0, found[3] + found[2] * 30 * 24 * 3600)))

    def test_it_compares_moments(self):
        self.reads('value-other-time-zone value-without-time-zone',
                   changed('dateTime', lambda _, found: ('value', 'dateTime', found[2] - 60 * (found[3] or 0))))

    def test_not_a_number_is_never_the_same(self):
        self.reads('value-not-a-number', nan_is_never_the_same)

    def test_infinity_loses_its_sign(self):
        def wrong(literal, version='1.2'):
            found = value(literal, version)
            return (*found[:2], 'INF') if literal[1] == '-1E400' else found
        self.reads('value-too-far-below-zero', wrong)

    def test_it_rounds_twice(self):
        self.reads('value-float-rounded-once', changed('float', by_way_of_double))

    def test_it_takes_each_character(self):
        self.finds('value-character-zero value-character-one-in-rdf11',
                   patch.dict(CHARACTERS, dict.fromkeys(CHARACTERS, values.re.compile('(?s:.*)'))))

    def test_it_uses_xml_10_for_rdf_12(self):
        self.finds('value-character-one-in-rdf12', patch.dict(CHARACTERS, {'1.2': CHARACTERS['1.1']}))

    def test_a_date_can_be_a_year(self):
        self.finds('datatype-date-is-no-year', patch.object(Space, 'of', spaces({'gYear': Space('date')})))

    def test_it_only_looks_at_things_in_the_graph(self):
        self.finds('datatype-shared-value-exists', patch.object(Closure, 'shared_values', lambda self: set()))

    def test_zero_is_negative(self):
        self.finds('datatype-shared-value-does-not-exist',
                   patch.object(Space, 'of', spaces({'negativeInteger': Space('decimal', True, None, 0)})))


class Texts(unittest.TestCase):
    def test_wrong_texts_are_found(self):
        for text, datatype in (('0', 'hexBinary'), ('AA=', 'base64Binary'), ('AB==', 'base64Binary'), ('AA  ==', 'base64Binary'), (' a', 'token'),
                               ('a  b', 'token'), ('P', 'duration'), ('P1YT', 'duration'), ('2001-02-29T00:00:00', 'dateTime'),
                               ('2000-01-01T24:00:01', 'dateTime'), ('2000-01-01T00:00:00+14:01', 'dateTime')):
            with self.assertRaises(IllTyped, msg=(text, datatype)):
                value(('literal', text, XSD + datatype, None, None))


if __name__ == '__main__':
    unittest.main()
