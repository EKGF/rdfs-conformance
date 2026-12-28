"""Prove the expected results of the suites from the text of the specification.

    python3 scripts/check_results.py            all suites
    python3 scripts/check_results.py <suite>    one, and say for each check how much is needed to find it

scripts/semantics.py has the axioms, the rules and the conditions of the specification, and no product. For "entails" and
"inconsistent" this is a proof. For "consistent" and "not-entails" it only says that nothing was found; there the title of a case
gives the reason.

For our own suite it also shows that the plain rules find a result exactly where sources/rdfs-rules/cases.toml says so, and that a
case with the name of a rule needs that rule.
"""
from __future__ import annotations

import json
import re
import sys
import tomllib
from dataclasses import dataclass
from functools import cached_property

import ntriples
import tables
from semantics import Setting, Step, follows
from suite_files import NTRIPLES, SUITES

OURS = 'rdfs-rules'
RULE = re.compile(r'rdf(?:D\d+a?|s\d+a?)(?=-|$)')
# These have no line in the table of rules.
OTHER_RULES = {'rdfD1', 'rdfD1a', 'rdfs1', 'rdfs4', 'rdfs14', 'rdfs14a'}


def settings(names: list[str], datatypes: list[str]):
    """The regimes and versions of a check, from their names in the list of profiles."""
    for name in names:
        regime = 'simple' if 'simple' in name or name.startswith('d-') else 'rdf' if 'rdf-entailment' in name else 'rdfs'
        versions = [f'1.{digit}' for digit in '12' if name.startswith((f'rdf1{digit}-', f'rdfs1{digit}'))]
        for version in versions or ['1.1', '1.2']:
            yield Setting.of(regime, version, datatypes)


@dataclass(frozen=True)
class Case:
    folder: str
    record: dict
    # What sources/rdfs-rules/cases.toml says about it.
    source: dict

    @cached_property
    def facts(self) -> dict[str, set[tuple]]:
        """The documents, by the name of the original."""
        found = {}
        for document in self.record['documents']:
            if document['media_type'] == NTRIPLES:
                text = (SUITES / self.folder / document['path']).read_text(encoding='utf-8')
                name = document['derived_from']['document'] if document['derived_from'] else document['name']
                found[name] = ntriples.read(text)
        return found

    def steps(self, check: dict):
        """The first step that finds what the check asks about, and whether it is found without the rule of the case."""
        premise, goal = self.facts[check['premise']], self.facts[check['goal']] if 'goal' in check else None
        rule = RULE.match(self.record['id']) if self.source else None
        for setting in settings(check['semantics'], check['recognized_datatypes'] or []):
            step = next((step for step in Step if follows(premise, goal, setting, step)), None)
            # The last step knows the semantic conditions too, and they repeat some rules.
            is_needed = not (rule and step) or not follows(premise, goal, setting, step, rule[0])
            yield setting, step, is_needed

    def problems(self, is_told: bool):
        for check in self.record['checks']:
            is_expected, told = check['kind'] in ('entails', 'inconsistent'), []
            for setting, step, is_needed in self.steps(check):
                told.append(f'{setting.version}: {step.name if step else "-"}')
                where = f'{self.folder}: {check["id"]}: {setting.regime} {setting.version}'
                if (step is not None) != is_expected:
                    yield f'{where}: the specification says otherwise'
                elif step and self.source and step.name.lower() != self.expected_step(setting.version):
                    yield f'{where}: found with {step.name.lower()}'
                elif not is_needed:
                    yield f'{where}: also found without the rule'
            if is_told:
                print(f'{check["id"]}: {", ".join(told)}', flush=True)

    def expected_step(self, version: str) -> str:
        step = self.source.get('step', 'patterns')
        return step if isinstance(step, str) else step[version]


def main() -> int:
    asked = sys.argv[1:]
    sources = tomllib.loads((tables.FOLDER / 'cases.toml').read_text(encoding='utf-8'))['case']
    ours = {source['id']: source for source in sources}
    wrong = []
    for folder in asked or sorted(path.parent.name for path in SUITES.glob('*/index.json')):
        index = json.loads((SUITES / folder / 'index.json').read_text(encoding='utf-8'))
        for record in index['cases']:
            wrong += Case(folder, record, ours[record['id']] if folder == OURS else {}).problems(bool(asked))
        print(f'{folder}: {sum(len(record["checks"]) for record in index["cases"])} checks of {len(index["cases"])} cases')
    names = {rule.name for rules in tables.rules().values() for rule in rules} | OTHER_RULES
    if missing := names - {match[0] for match in map(RULE.match, ours) if match}:
        wrong.append(f'no case for {", ".join(sorted(missing))}')
    print('\n'.join(wrong) or 'all results follow from the specification')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
