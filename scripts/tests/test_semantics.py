"""Tests of the program that proves the results. A mistake in it could hide a wrong case."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ntriples  # noqa: E402
from ntriples import RDF, XSD  # noqa: E402
from semantics import Setting, Step, follows  # noqa: E402
from values import IllTyped, Space, value  # noqa: E402


def literal(text, datatype, language=None):
    return ('literal', text, datatype, language, None)


class Reader(unittest.TestCase):
    def test_it_reads_terms_of_rdf_12(self):
        fact, = ntriples.read('_:a <p> <<( <s> <q> "\\u00e9\\n"@en--ltr )>> . # a comment\n\n# only a comment\n')
        text = ('literal', 'é\n', RDF + 'dirLangString', 'en', 'ltr')
        self.assertEqual(fact, (('blank', 'a'), ('iri', 'p'), ('triple', ('iri', 's'), ('iri', 'q'), text)))

    def test_it_refuses_what_it_cannot_read(self):
        for line in ('<s> <p> .', '<s> <p> <o>', '<s> <p> <o> . <s>', '<s> <p> x .', '<s> <p> <<( <a> <b> )>> .'):
            with self.assertRaises(ValueError, msg=line):
                ntriples.read(line)


class Values(unittest.TestCase):
    def is_same(self, datatype, one, two):
        return value(literal(one, datatype)) == value(literal(two, datatype))

    def test_numbers_are_rounded_as_xml_schema_says(self):
        self.assertTrue(self.is_same(XSD + 'float', '16777216.5', '16777216'))
        self.assertTrue(self.is_same(XSD + 'float', '16777219', '16777220'))
        self.assertFalse(self.is_same(XSD + 'float', '16777214.5', '16777215'))
        self.assertTrue(self.is_same(XSD + 'float', '3.4028236e38', 'INF'))
        self.assertFalse(self.is_same(XSD + 'float', '3.4028235e38', 'INF'))
        self.assertFalse(self.is_same(XSD + 'float', '1e-45', '0'))
        self.assertTrue(self.is_same(XSD + 'float', '1e-46', '0'))
        self.assertFalse(self.is_same(XSD + 'double', '-0', '0'))

    def test_doubles_agree_with_python(self):
        for text in ('0.1', '1e308', '1.7976931348623157e308', '5e-324', '2.2250738585072014e-308', '9007199254740993', '1e23'):
            _, _, (whole, exponent) = value(literal(text, XSD + 'double'))
            self.assertEqual(whole * 2.0 ** exponent if exponent > -1000 else float(whole) * 2.0**-900 * 2.0**(exponent + 900),
                             float(text), text)

    def test_wrong_texts_are_found(self):
        for text, datatype in ((' 3 ', 'int'), ('', 'integer'), ('128', 'byte'), ('1.', 'integer'), ('TRUE', 'boolean'),
                               ('1e2', 'decimal'), ('P', 'yearMonthDuration'), ('P1DT', 'dayTimeDuration')):
            with self.assertRaises(IllTyped, msg=text):
                value(literal(text, XSD + datatype))
        for text in ('{"a":1,"a":2}', '[1,]', 'NaN', "'x'"):
            with self.assertRaises(IllTyped, msg=text):
                value(literal(text, RDF + 'JSON'))

    def test_an_unknown_datatype_is_an_error_and_no_guess(self):
        with self.assertRaises(NotImplementedError):
            value(literal('2026-12-28', XSD + 'date'))

    def test_what_two_datatypes_share(self):
        byte, unsigned = Space.of(XSD + 'byte'), Space.of(XSD + 'unsignedByte')
        self.assertEqual(byte.shared(unsigned), Space('decimal', True, 0, 127))
        self.assertIsNone(byte.shared(Space.of(XSD + 'boolean')))
        self.assertTrue(byte.within(Space.of(XSD + 'decimal')))
        self.assertFalse(Space.of(XSD + 'decimal').within(Space.of(XSD + 'integer')))
        self.assertEqual(byte.pieces(unsigned), [Space('decimal', True, 0, 127), Space('decimal', True, -128, -1)])


class Semantics(unittest.TestCase):
    def follows(self, premise, goal, regime='rdfs', version='1.2', datatypes=()):
        setting = Setting.of(regime, version, list(datatypes))
        return follows(ntriples.read(premise), None if goal is None else ntriples.read(goal), setting, Step.CASES)

    def test_everything_follows_from_a_contradiction(self):
        wrong = f'<a> <p> "x"^^<{XSD}byte> .'
        self.assertTrue(self.follows(wrong, '<b> <q> <c> .', datatypes=[XSD + 'byte']))
        self.assertFalse(self.follows(wrong, '<b> <q> <c> .'))

    def test_the_empty_goal_always_follows(self):
        self.assertTrue(self.follows('', '', 'simple'))

    def test_a_label_of_the_goal_is_not_one_of_the_premise(self):
        self.assertTrue(self.follows('<a> <p> <b> . \n _:x <q> <c> .', '<a> <p> _:x .', 'simple'))

    def test_each_regime_adds_something(self):
        is_property = f'<p> <{RDF}type> <{RDF}Property> .'
        self.assertFalse(self.follows('<a> <p> <b> .', is_property, 'simple'))
        self.assertTrue(self.follows('<a> <p> <b> .', is_property, 'rdf'))
        resource = f'<a> <{RDF}type> <http://www.w3.org/2000/01/rdf-schema#Resource> .'
        self.assertFalse(self.follows('<a> <p> <b> .', resource, 'rdf'))
        self.assertTrue(self.follows('<a> <p> <b> .', resource, 'rdfs'))


if __name__ == '__main__':
    unittest.main()
