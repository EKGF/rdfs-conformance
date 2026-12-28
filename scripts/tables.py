"""The axioms and rules of the specification, from sources/rdfs-rules. Standard library only."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ntriples import iri

FOLDER = Path(__file__).resolve().parent.parent / 'sources/rdfs-rules'


@cache
def _sections(name: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    for line in (FOLDER / name).read_text(encoding='utf-8').splitlines():
        if line.startswith('['):
            sections[line.strip('[]')] = []
        elif line and not line.startswith('#'):
            next(reversed(sections.values())).append(line)
    return sections


def _term(word: str) -> tuple:
    return ('variable', word) if word.startswith('?') else iri(word)


@dataclass(frozen=True)
class Rule:
    name: str
    body: tuple[tuple, ...]
    head: tuple


@cache
def rules() -> dict[str, list[Rule]]:
    """The rules of each regime."""
    def rule(line: str) -> Rule:
        name, text = line.split(': ', 1)
        body, head = text.split(' => ')
        return Rule(name, tuple(tuple(map(_term, part.split())) for part in body.split(' . ')),
                    tuple(map(_term, head.split())))
    return {regime: [rule(line) for line in lines] for regime, lines in _sections('rules.txt').items()}


def axioms(regime: str, version: str, containers: set[tuple]) -> set[tuple]:
    """The axioms of a regime, for the given properties rdf:_1, rdf:_2 and so on."""
    sections = _sections('axioms.txt')
    lines = sections['rdf'] + (sections['rdfs'] if regime == 'rdfs' else []) if regime != 'simple' else []
    facts = set()
    for line in lines:
        words, _, note = line.partition('#')
        if note and version == '1.1':
            continue
        fact = tuple(map(iri, words.split()))
        if fact[0] == iri('rdf:_1'):
            facts |= {(container, *fact[1:]) for container in containers}
        else:
            facts.add(fact)
    return facts
