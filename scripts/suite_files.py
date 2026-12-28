"""Writes the files of a suite, or compares them with what is there. Standard library only."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITES = ROOT / 'suites'
NTRIPLES, TURTLE = 'application/n-triples', 'text/turtle'


def tokens(regime: str, versions: list[str], has_datatypes: bool) -> list[str]:
    """The names of a regime in the list of profiles. Simple entailment with datatypes has a name of its own."""
    if regime == 'simple':
        return ['d-entailment'] if has_datatypes else [f'rdf{v.replace(".", "")}-simple-entailment' for v in versions]
    return [f'rdf{v.replace(".", "")}-rdf-entailment' if regime == 'rdf' else f'rdfs{v.replace(".", "")}' for v in versions]


def document(name: str, path: str, media_type: str, base: str | None, content: bytes, derived: dict | None = None) -> dict:
    return {'name': name, 'path': path, 'media_type': media_type, 'base': base, 'declared_encoding': None,
            'sha256': hashlib.sha256(content).hexdigest(), 'derived_from': derived}


def check(case: str, kind: str, profiles: list[str], datatypes: list[str] | None) -> dict:
    goal = {'goal': 'goal', 'goal_alternatives': []} if kind.endswith('entails') else {}
    return {'id': f'{case}/{kind}', 'kind': kind, 'premise': 'premise', 'premise_alternatives': [], **goal,
            'profiles': profiles, 'semantics': profiles,
            'recognized_datatypes': None if datatypes is None else sorted(datatypes), 'errata': [], 'corrected': None}


def write(folder: str, suite: dict, cases: list[dict], files: dict[str, bytes], is_check: bool) -> int:
    """Write suites/<folder>, or only say what differs."""
    cases = sorted(cases, key=lambda case: case['id'].encode())
    if len({case['id'].lower() for case in cases}) != len(cases):
        raise ValueError('two cases have the same id')
    wanted = {SUITES / folder / path: content for path, content in files.items()}
    index = {'format': 1, 'suite': suite, 'cases': cases, 'errata': []}
    wanted[SUITES / folder / 'index.json'] = (json.dumps(index, ensure_ascii=False, indent=2) + '\n').encode()
    there = {path for path in (SUITES / folder).rglob('*') if path.is_file()}
    if is_check:
        wrong = sorted(path for path in wanted.keys() | there
                       if path not in there or path not in wanted or path.read_bytes() != wanted[path])
        print('\n'.join(f'differs: {path.relative_to(ROOT)}' for path in wrong) or f'the same: {len(wanted)} files')
        return 1 if wrong else 0
    shutil.rmtree(SUITES / folder, ignore_errors=True)
    for path, content in wanted.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f'wrote {folder}: {len(cases)} cases, {len(wanted)} files')
    return 0
