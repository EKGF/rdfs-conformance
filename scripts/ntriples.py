"""Reads N-Triples of RDF 1.1 and 1.2 into plain tuples. Standard library only.

A term is ('iri', text), ('blank', label), ('literal', text, datatype, language, direction) or
('triple', subject, predicate, object). A fact is a tuple of three terms.
"""
from __future__ import annotations

import re

RDF = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#'
RDFS = 'http://www.w3.org/2000/01/rdf-schema#'
XSD = 'http://www.w3.org/2001/XMLSchema#'
PREFIXES = {'rdf': RDF, 'rdfs': RDFS, 'xsd': XSD, '': 'http://example.org/'}
TOKEN = re.compile(r'''\s*(?:
    <<\((?P<open>) | \)>>(?P<close>) | <(?P<iri>[^<>"\s]*)> | _:(?P<blank>[\w-]+)
    | "(?P<text>(?:[^"\\]|\\.)*)"(?:\^\^<(?P<datatype>[^>]*)>|@(?P<language>[A-Za-z0-9-]+?)(?:--(?P<direction>ltr|rtl))?(?![\w-]))?
    | (?P<end>\.) | (?P<comment>\#.*) )''', re.VERBOSE)
ESCAPES = {'t': '\t', 'b': '\b', 'n': '\n', 'r': '\r', 'f': '\f', '"': '"', "'": "'", '\\': '\\'}


def iri(name: str) -> tuple:
    """The term of a short name such as rdfs:Class."""
    prefix, local = name.split(':', 1)
    return ('iri', PREFIXES[prefix] + local)


def unescape(text: str) -> str:
    def one(match: re.Match) -> str:
        code = match[1] or match[2]
        return chr(int(code, 16)) if code else ESCAPES[match[3]]
    return re.sub(r'\\(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|(.))', one, text)


def _tokens(line: str):
    place = 0
    while line[place:].strip():
        match = TOKEN.match(line, place)
        if match is None:
            raise ValueError(f'cannot read {line[place:]!r}')
        place = match.end()
        yield match


def _literal(match: re.Match) -> tuple:
    language, direction = match['language'], match['direction']
    kind = 'dirLangString' if direction else 'langString'
    datatype = RDF + kind if language else match['datatype'] or XSD + 'string'
    return ('literal', unescape(match['text']), datatype, language, direction)


def read(text: str) -> set[tuple]:
    """The facts of a document."""
    facts = set()
    for line in text.splitlines():
        stack: list[list[tuple]] = [[]]
        ended = False
        for match in _tokens(line):
            kind = match.lastgroup if match['text'] is None else 'text'
            if kind == 'comment':
                break
            if ended:
                raise ValueError(f'something after the end: {line!r}')
            if kind == 'open':
                stack.append([])
            elif kind == 'close':
                inner = stack.pop()
                if len(inner) != 3 or not stack:
                    raise ValueError(f'a triple term has three parts: {line!r}')
                stack[-1].append(('triple', *inner))
            elif kind == 'end':
                ended = True
            else:
                stack[-1].append(_literal(match) if kind == 'text' else (kind, unescape(match[kind])))
        if stack == [[]] and not ended:
            continue
        if not ended or len(stack) != 1 or len(stack[0]) != 3:
            raise ValueError(f'not a fact: {line!r}')
        facts.add(tuple(stack[0]))
    return facts
