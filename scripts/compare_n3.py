"""Compare the versions in N-Triples with what another program, N3.js, reads in the original.

    pnpm --dir scripts/n3 install --frozen-lockfile
    python3 scripts/compare_n3.py

A test of the crate does the same with a third program. The case of a language tag does not count.
"""
from __future__ import annotations

import json
import subprocess
import sys

import ntriples
from suite_files import ROOT, SUITES


def plain(term: list | tuple) -> tuple:
    if term[0] == 'triple':
        return ('triple', *map(plain, term[1:]))
    if term[0] == 'literal' and term[3]:
        return (*term[:3], term[3].lower(), term[4])
    return tuple(term)


def is_same(ours: set[tuple], theirs: set[tuple], names: dict[tuple, tuple]) -> bool:
    """Whether the facts are the same with other labels for the blank nodes, one label for each."""
    if not ours:
        return not theirs
    fact = min(ours, key=repr)
    for other in theirs:
        found = dict(names)
        if all(map(lambda one, two: _fits(one, two, found), fact, other)) \
                and is_same(ours - {fact}, theirs - {other}, found):
            return True
    return False


def _fits(one: tuple, two: tuple, names: dict[tuple, tuple]) -> bool:
    if one[0] != two[0]:
        return False
    if one[0] == 'blank':
        return names[one] == two if one in names else two not in names.values() and not names.update({one: two})
    if one[0] == 'triple':
        return all(_fits(a, b, names) for a, b in zip(one[1:], two[1:]))
    return one == two


def main() -> int:
    pairs = []
    for index in sorted(SUITES.glob('*/index.json')):
        for case in json.loads(index.read_text(encoding='utf-8'))['cases']:
            documents = {document['name']: document for document in case['documents']}
            pairs += [(index.parent / documents[document['derived_from']['document']]['path'], index.parent / document['path'],
                       documents[document['derived_from']['document']]['base'])
                      for document in documents.values() if document['derived_from']]
    asked = [f'{base}={original}' for original, _, base in pairs]
    lines = subprocess.check_output(['node', ROOT / 'scripts/n3/read.mjs', *asked], encoding='utf-8').splitlines()
    wrong = []
    for (original, converted, _), line in zip(pairs, lines, strict=True):
        theirs = {tuple(map(plain, fact)) for fact in json.loads(line)}
        ours = {tuple(map(plain, fact)) for fact in ntriples.read(converted.read_text(encoding='utf-8'))}
        if not is_same(ours, theirs, {}):
            wrong.append(f'{converted.relative_to(ROOT)} has other facts than {original.name}')
    print('\n'.join(wrong) or f'{len(pairs)} conversions have the facts of their originals')
    return 1 if wrong or not pairs else 0


if __name__ == '__main__':
    sys.exit(main())
