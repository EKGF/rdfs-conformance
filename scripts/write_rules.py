# /// script
# requires-python = ">=3.11"
# dependencies = ["rdflib==7.6.0", "pyoxigraph==0.5.14"]
# ///
"""Write the suite rdfs-rules from sources/rdfs-rules/cases.toml.

    uv run scripts/write_rules.py           write suites/rdfs-rules
    uv run scripts/write_rules.py --check   only compare, and fail if something differs
"""
from __future__ import annotations

import sys
import tomllib

import suite_files
import tables
import turtle
from ntriples import PREFIXES, iri

SOURCE = tables.FOLDER / 'cases.toml'
HEAD = ''.join(f'@prefix {prefix}: <{address}> .\n' for prefix, address in PREFIXES.items())
VERSIONS = ['1.1', '1.2']
SUITE = {
    'id': 'rdfs-rules', 'title': 'Small cases for the rules and the semantics of RDF and RDFS',
    'source': 'https://www.w3.org/TR/2026/CRD-rdf12-semantics-20261217/', 'retrieved': None,
    'licence': 'https://spdx.org/licenses/MIT', 'archive': None,
}


class Case:
    def __init__(self, entry: dict) -> None:
        self.id, self.title, self.kind = entry.pop('id'), entry.pop('title'), entry.pop('kind')
        self.regime, self.versions = entry.pop('regime', 'rdfs'), entry.pop('versions', VERSIONS)
        self.datatypes = [iri(name)[1] for name in entry.pop('datatypes', [])]
        entry.pop('step', None)
        self.files = {'premise': self.facts(entry.pop('premise'))}
        if 'goal' in entry:
            self.files['goal'] = self.facts(entry.pop('goal') + ' .')
        if 'goal_axioms' in entry:
            axioms = tables.axioms(entry.pop('goal_axioms'), self.versions[0], {iri('rdf:_1')})
            lines = sorted(' '.join(f'<{name}>' for _, name in fact) for fact in axioms)
            self.files['goal'] = ''.join(f'{line} .\n' for line in lines).encode()
        if entry or ('goal' in self.files) != self.kind.endswith('entails'):
            raise ValueError(f'{self.id}: the fields do not fit the kind')

    @staticmethod
    def facts(text: str) -> bytes:
        return turtle.convert((HEAD + text).encode(), None, '1.2')

    def path(self, name: str) -> str:
        return f'cases/{self.id}/{name}.nt'

    def record(self) -> dict:
        has_datatypes = self.regime != 'simple' or bool(self.datatypes)
        profiles = suite_files.tokens(self.regime, self.versions, has_datatypes)
        # From a contradiction follows everything, so a case with a goal also asks whether its premise is free of one.
        kinds = ['consistent', self.kind] if 'goal' in self.files else [self.kind]
        return {
            'id': self.id, 'name': self.id, 'iri': None, 'title': self.title, 'origin': 'own',
            'documents': [suite_files.document(name, self.path(name), suite_files.NTRIPLES, None, content)
                          for name, content in self.files.items()],
            'imports': [],
            'checks': [suite_files.check(self.id, kind, profiles, self.datatypes if has_datatypes else None)
                       for kind in kinds],
        }


def main() -> int:
    cases = [Case(entry) for entry in tomllib.loads(SOURCE.read_text(encoding='utf-8'))['case']]
    files = {case.path(name): content for case in cases for name, content in case.files.items()}
    return suite_files.write('rdfs-rules', SUITE, [case.record() for case in cases], files, '--check' in sys.argv[1:])


if __name__ == '__main__':
    sys.exit(main())
