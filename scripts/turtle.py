"""Reads Turtle and writes N-Triples that are always the same.

Blank nodes are numbered in the order in which they first occur, and the lines keep the order of the document.
rdflib reads RDF 1.1 and keeps the text of language tags. It does not know RDF 1.2, so pyoxigraph reads that.
"""
from __future__ import annotations

import pyoxigraph
import rdflib
from importlib.metadata import version

import ntriples
from ntriples import XSD

# Keep the text of a literal: 01 must not become 1.
rdflib.NORMALIZE_LITERALS = False
ESCAPES = {'\\': '\\\\', '"': '\\"', '\n': '\\n', '\r': '\\r', '\t': '\\t'}


class _Recorder(rdflib.Graph):
    """A graph that remembers the order of its facts."""

    def __init__(self) -> None:
        super().__init__()
        self.order: dict[tuple, None] = {}

    def add(self, triple):
        self.order.setdefault(triple)
        return super().add(triple)


def _written(character: str) -> str:
    is_control = character < ' ' or character == '\x7f'
    return ESCAPES.get(character, f'\\u{ord(character):04X}' if is_control else character)


def _of_rdflib(term) -> tuple:
    if isinstance(term, rdflib.URIRef):
        return ('iri', str(term))
    if isinstance(term, rdflib.BNode):
        return ('blank', str(term))
    return ('literal', str(term), str(term.datatype or XSD + 'string'), term.language, None)


def _of_pyoxigraph(term) -> tuple:
    if isinstance(term, pyoxigraph.NamedNode):
        return ('iri', term.value)
    if isinstance(term, pyoxigraph.BlankNode):
        return ('blank', term.value)
    if isinstance(term, pyoxigraph.Triple):
        return ('triple', *map(_of_pyoxigraph, (term.subject, term.predicate, term.object)))
    fact, = ntriples.read(f'<urn:s> <urn:p> {term} .')
    return fact[2]


def facts(turtle: bytes, base: str | None, rdf: str) -> list[tuple]:
    """The facts of a document, in its order."""
    if rdf == '1.1':
        graph = _Recorder()
        graph.parse(data=turtle, format='turtle', publicID=base)
        return [tuple(map(_of_rdflib, fact)) for fact in graph.order]
    read = pyoxigraph.parse(turtle, format=pyoxigraph.RdfFormat.TURTLE, base_iri=base)
    found = (tuple(map(_of_pyoxigraph, (fact.subject, fact.predicate, fact.object))) for fact in read)
    return list(dict.fromkeys(found))


def tool(rdf: str) -> dict[str, str]:
    name = 'rdflib' if rdf == '1.1' else 'pyoxigraph'
    return {'tool': name, 'version': version(name)}


def convert(turtle: bytes, base: str | None, rdf: str) -> bytes:
    """The facts of a document in N-Triples."""
    names: dict[str, str] = {}

    def text(term: tuple) -> str:
        match term:
            case ('iri', value):
                return f'<{value}>'
            case ('blank', label):
                return names.setdefault(label, f'_:b{len(names)}')
            case ('triple', *parts):
                return f'<<( {" ".join(map(text, parts))} )>>'
        _, value, datatype, language, direction = term
        quoted = '"' + ''.join(map(_written, value)) + '"'
        if language:
            return f'{quoted}@{language}' + (f'--{direction}' if direction else '')
        return quoted if datatype == XSD + 'string' else f'{quoted}^^<{datatype}>'

    return ''.join(f'{" ".join(map(text, fact))} .\n' for fact in facts(turtle, base, rdf)).encode()
