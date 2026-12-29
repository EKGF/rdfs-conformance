"""Says what follows from a graph, from nothing but the text of the specification. Standard library only.

It works in four steps. Each finds more than the one before:

- PATTERNS: the entailment patterns, on RDF as it can be written.
- GENERAL: the same, where a literal or a triple term may be a subject, and a blank node a predicate (appendix A).
- VALUES: also the values of literals, and which values two datatypes share (the semantic conditions of sections 7 to 9).
- CASES: also tries each value of a thing that can have only a few values.

The specification believes that GENERAL finds everything if only the required datatypes are recognized. For others CASES is not
complete either.
"""
from __future__ import annotations

import enum
import re
from dataclasses import dataclass

import tables
from ntriples import RDF, XSD, iri
from values import IllTyped, Space, value

TYPE, PROPERTY, RESOURCE = iri('rdf:type'), iri('rdf:Property'), iri('rdfs:Resource')
PROPOSITION, DATATYPE, SUBCLASS = iri('rdfs:Proposition'), iri('rdfs:Datatype'), iri('rdfs:subClassOf')
CONTAINER = re.compile(re.escape(RDF) + r'_[1-9][0-9]*')


class Step(enum.IntEnum):
    PATTERNS = 1
    GENERAL = 2
    VALUES = 3
    CASES = 4


@dataclass(frozen=True)
class Setting:
    """Under which rules a question is asked."""
    regime: str
    version: str
    datatypes: frozenset[str]

    @classmethod
    def of(cls, regime: str, version: str, datatypes: list[str]) -> Setting:
        required = [XSD + 'string', RDF + 'langString'] + ([RDF + 'dirLangString'] if version == '1.2' else [])
        return cls(regime, version, frozenset(datatypes) | (frozenset() if regime == 'simple' else frozenset(required)))


class Contradiction(Exception):
    """The graph is false whatever its names stand for."""


def parts(term: tuple):
    """The term and all terms in it."""
    yield term
    if term[0] == 'triple':
        for part in term[1:]:
            yield from parts(part)


def depth(term: tuple) -> int:
    """How deep triple terms are nested in it."""
    return 1 + max(map(depth, term[1:])) if term[0] == 'triple' else 0


def replace(term: tuple, change) -> tuple:
    """The term with `change` applied to its smallest parts first."""
    if term[0] == 'triple':
        term = ('triple', *(replace(part, change) for part in term[1:]))
    return change(term)


class Graph:
    """Facts, with an index by predicate."""

    def __init__(self) -> None:
        self.facts: set[tuple] = set()
        self.by_predicate: dict[tuple, set[tuple]] = {}
        self.terms: set[tuple] = set()

    def add(self, facts: set[tuple]) -> bool:
        new = facts - self.facts
        self.facts |= new
        for fact in new:
            self.by_predicate.setdefault(fact[1], set()).add(fact)
            self.terms.update(part for term in fact for part in parts(term))
        return bool(new)

    def match(self, patterns: tuple[tuple, ...], known: dict, variable: str):
        """The ways to fill in the variables so that all patterns are facts."""
        if not patterns:
            yield known
            return
        # The pattern with the fewest candidates first.
        def candidates(pattern: tuple) -> set[tuple]:
            predicate = known.get(pattern[1], pattern[1])
            return self.facts if predicate[0] == variable else self.by_predicate.get(predicate, set())
        first = min(patterns, key=lambda pattern: len(candidates(pattern)))
        others = tuple(pattern for pattern in patterns if pattern is not first)
        for fact in list(candidates(first)):
            meaning = self.fit(('triple', *first), ('triple', *fact), known, variable)
            if meaning is not None:
                yield from self.match(others, meaning, variable)

    def fit(self, pattern: tuple, term: tuple, known: dict, variable: str) -> dict | None:
        if pattern[0] == variable:
            if pattern in known:
                return known if known[pattern] == term else None
            return known | {pattern: term}
        if pattern[0] == 'triple' and term[0] == 'triple':
            for one, other in zip(pattern[1:], term[1:]):
                known = self.fit(one, other, known, variable)
                if known is None:
                    return None
            return known
        return known if pattern == term else None


class Closure:
    """A graph with everything that follows and that matters for a goal."""

    def __init__(self, premise: set[tuple], goal: set[tuple], setting: Setting, step: Step,
                 without: str | None, limits: dict[tuple, Space]) -> None:
        self.setting, self.step, self.without, self.limits = setting, step, without, limits
        self.is_rdfs, self.is_rdf = setting.regime == 'rdfs', setting.regime != 'simple'
        self.graph = Graph()
        rules = tables.rules()['rdf'] * self.is_rdf + tables.rules()['rdfs'] * self.is_rdfs
        self.rules = [rule for rule in rules if rule.name != without]
        self.spaces = {('iri', name): Space.of(name) for name in setting.datatypes} if step >= Step.VALUES else {}
        facts = {self.denoted(fact) for fact in premise}
        # A goal with a literal without a value is never true. It only follows from a contradiction.
        self.is_possible = True
        try:
            self.goal = {self.denoted(fact) for fact in goal}
        except Contradiction:
            self.goal, self.is_possible = set(), False
        asked = {part for fact in self.goal for term in fact for part in parts(term)}
        # Not the triple terms: such a term stands for nothing if its predicate is no property.
        self.asked = {term for term in asked if term[0] not in ('goal', 'triple')}
        self.wanted = sorted((term for term in asked if term[0] == 'triple'), key=lambda term: len(list(parts(term))))
        in_premise = {part for fact in facts for term in fact for part in parts(term)}
        # A goal cannot ask for triple terms that are nested deeper than this.
        self.deepest = max(map(depth, in_premise), default=0) + sum(map(depth, self.wanted))
        everything = asked | in_premise
        containers = {term for term in everything if term[0] == 'iri' and CONTAINER.fullmatch(term[1])}
        self.add(facts)
        self.add(tables.axioms(setting.regime, setting.version, containers or {iri('rdf:_1')}))
        self.add(self.about_every_graph())
        self.complete()

    def denoted(self, fact: tuple) -> tuple:
        def meaning(term: tuple) -> tuple:
            if term[0] != 'literal':
                return term
            if self.step >= Step.VALUES and term[2] in self.setting.datatypes:
                try:
                    return value(term, self.setting.version)
                except IllTyped:
                    raise Contradiction from None
            # In RDF 1.2 the case of a language tag is no part of the literal.
            return (*term[:3], term[3].lower(), term[4]) if term[3] and self.setting.version == '1.2' else term
        return tuple(replace(term, meaning) for term in fact)

    def add(self, facts: set[tuple]) -> bool:
        if self.step == Step.PATTERNS:
            facts = {fact for fact in facts if fact[0][0] in ('iri', 'blank') and fact[1][0] == 'iri'}
        return self.graph.add(facts)

    def about_every_graph(self) -> set[tuple]:
        """rdfD1a, rdfs1, rdfs4 and rdfs14a, and what the goal names."""
        names = {('iri', name) for name in self.setting.datatypes}
        facts = set()
        # RDF 1.1 has no pattern for it, but its semantic conditions say it too: these datatypes have values.
        if self.uses('rdfD1a') and (self.setting.version == '1.2' or self.step >= Step.VALUES):
            facts |= {(('blank', f'some {name[1]}'), TYPE, name) for name in names}
        if self.is_rdf and self.step >= Step.VALUES:
            facts |= self.shared_values()
        if self.uses('rdfs1'):
            facts |= {(name, TYPE, DATATYPE) for name in names}
        if self.uses('rdfs4'):
            facts |= {(term, TYPE, RESOURCE) for term in self.asked}
        if self.uses('rdfs14a'):
            facts.add((('blank', 'some proposition'), TYPE, PROPOSITION))
        if self.uses('rdfD1') and self.step >= Step.GENERAL:
            facts |= {self.typed(term) for term in self.asked if self.is_recognized(term)}
        return facts

    def shared_values(self) -> set[tuple]:
        """A thing in all the datatypes that the goal asks of one blank node, if these share a value."""
        facts = set()
        for node in {fact[0] for fact in self.goal if fact[0][0] == 'goal'}:
            names = sorted(kind for thing, relation, kind in self.goal if thing == node and relation == TYPE and kind in self.spaces)
            shared = self.spaces[names[0]] if names else None
            for name in names[1:]:
                shared = shared and shared.shared(self.spaces[name])
            # With one datatype this is what rdfD1a says, so it stays away if that rule does.
            if shared and (len(names) > 1 or self.without is None):
                facts |= {(('blank', f'some value of {names}'), TYPE, name) for name in names}
        return facts

    def uses(self, rule: str) -> bool:
        """Whether a rule that is not in the table is a part of the regime."""
        is_there = self.is_rdfs if rule.startswith('rdfs') else self.is_rdf
        return is_there and rule != self.without and (self.setting.version == '1.2' or not rule.startswith('rdfs14'))

    def is_recognized(self, term: tuple) -> bool:
        return term[0] == 'literal' and term[2] in self.setting.datatypes

    @staticmethod
    def typed(literal: tuple) -> tuple:
        return (literal, TYPE, ('iri', literal[2]))

    def complete(self) -> None:
        while True:
            new = set()
            for rule in self.rules:
                for meaning in self.graph.match(rule.body, {}, 'variable'):
                    new.add(tuple(meaning.get(term, term) for term in rule.head))
            if self.is_rdf:
                new |= self.about_terms()
            if self.step >= Step.VALUES:
                new |= self.about_values()
            if not self.add(new):
                return

    def about_terms(self) -> set[tuple]:
        """rdfD1 and rdfs14, GrdfD1 and Grdfs14, rdfs4, and rdfD2 for the triples inside triple terms."""
        terms = self.graph.terms
        facts = {(term[2], TYPE, PROPERTY) for term in terms if term[0] == 'triple' and self.without != 'rdfD2'}
        if self.uses('rdfs4'):
            facts |= {(term, TYPE, RESOURCE) for term in terms}
        if self.step == Step.PATTERNS:
            for fact in self.graph.facts:
                for part in {part for term in fact for part in parts(term)}:
                    if self.is_recognized(part) and self.uses('rdfD1'):
                        facts |= self.hidden(fact, part, ('iri', part[2]))
                    elif part[0] == 'triple' and self.uses('rdfs14'):
                        facts |= self.hidden(fact, part, PROPOSITION)
            return facts
        if self.uses('rdfD1'):
            facts |= {self.typed(term) for term in terms if self.is_recognized(term)}
        if self.uses('rdfs14'):
            facts |= {(term, TYPE, PROPOSITION) for term in terms if term[0] == 'triple'}
            facts |= {(term, TYPE, PROPOSITION) for term in self.imagined()}
        return facts

    @staticmethod
    def hidden(fact: tuple, part: tuple, kind: tuple) -> set[tuple]:
        """The fact with a new blank node in the place of a part, and the kind of that node."""
        node = ('blank', f'for {part} in {fact}')
        return {tuple(replace(term, lambda term: node if term == part else term) for term in fact), (node, TYPE, kind)}

    def imagined(self) -> set[tuple]:
        """The triple terms that the goal asks for. There is a proposition for each subject, property and object, so also for
        those that no fact has. The rule Grdfs14 gives all of them; these are the ones that can matter."""
        things = {fact[0] for fact in self.graph.by_predicate.get(TYPE, ()) if fact[2] == RESOURCE}
        properties = {fact[0] for fact in self.graph.by_predicate.get(TYPE, ()) if fact[2] == PROPERTY}
        found: set[tuple] = set()
        for wanted in self.wanted:
            choices = []
            for place, part in enumerate(wanted[1:]):
                pool = properties if place == 1 else things | found
                choices.append([term for term in pool if self.graph.fit(part, term, {}, 'goal') is not None])
            for subject in choices[0]:
                for predicate in choices[1]:
                    for other in choices[2]:
                        term = ('triple', subject, predicate, other)
                        if depth(term) <= self.deepest and self.graph.fit(wanted, term, {}, 'goal') is not None:
                            found.add(term)
        return found

    def about_values(self) -> set[tuple]:
        """The second semantic condition of RDF, and the conditions on the classes of datatypes."""
        facts, regions = set(), self.regions()
        for term in self.graph.terms:
            if term[0] == 'value':
                facts |= {(term, TYPE, name) for name, space in self.spaces.items() if self.is_rdf and space.has(term)}
        for term, region in regions.items():
            facts |= {(term, TYPE, name) for name, space in self.spaces.items() if region.within(space)}
        for lower, _, upper in self.graph.by_predicate.get(SUBCLASS, ()) if self.is_rdfs else ():
            if lower in self.spaces and upper in self.spaces and not self.spaces[lower].within(self.spaces[upper]):
                raise Contradiction
        return facts

    def regions(self) -> dict[tuple, Space]:
        """The values that each thing in a recognized datatype can have."""
        regions = dict(self.limits)
        for term, _, kind in self.graph.by_predicate.get(TYPE, ()):
            space = self.spaces.get(kind)
            if space is None or term[0] == 'triple' or not self.is_rdf:
                continue
            if term[0] == 'value':
                if not space.has(term):
                    raise Contradiction
                continue
            shared = regions[term].shared(space) if term in regions else space
            if shared is None:
                raise Contradiction
            regions[term] = shared
        return regions

    def has_goal(self) -> bool:
        return self.is_possible and next(self.graph.match(tuple(self.goal), {}, 'goal'), None) is not None


def follows(premise: set[tuple], goal: set[tuple] | None, setting: Setting, step: Step, without: str | None = None) -> bool:
    """Whether the goal follows, or for no goal whether the premise has a contradiction. It can leave one rule out."""
    apart = {tuple(replace(term, lambda term: ('goal', *term[1:]) if term[0] == 'blank' else term) for term in fact)
             for fact in goal or set()}
    return Question(goal is not None, setting, step, without).holds(premise, apart, {})


@dataclass(frozen=True)
class Question:
    has_goal: bool
    setting: Setting
    step: Step
    without: str | None

    def holds(self, premise: set[tuple], goal: set[tuple], limits: dict[tuple, Space]) -> bool:
        """Whether it holds in every case. `limits` says which values some things can have in this case."""
        try:
            closure = Closure(premise, goal, self.setting, self.step, self.without, limits)
        except Contradiction:
            return True
        if self.has_goal and closure.has_goal():
            return True
        if self.step < Step.CASES:
            return False
        for thing, region in sorted(closure.regions().items(), key=repr):
            if thing[1].startswith('some '):
                # From rdfD1a. It may be any value, so there is nothing to try.
                continue
            if values := region.few():
                def known(facts: set[tuple], found: tuple) -> set[tuple]:
                    return {tuple(replace(term, lambda term: found if term == thing else term) for term in fact)
                            for fact in facts}
                # The value takes the place of the thing, so nothing is left to limit.
                less = {term: limit for term, limit in limits.items() if term != thing}
                return all(self.holds(known(premise, found), known(goal, found), less) for found in values)
            for space in closure.spaces.values():
                pieces = region.pieces(space)
                if len(pieces) > 1:
                    return all(self.holds(premise, goal, limits | {thing: piece}) for piece in pieces)
        return False
