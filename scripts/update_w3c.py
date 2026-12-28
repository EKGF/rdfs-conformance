# /// script
# requires-python = ">=3.11"
# dependencies = ["rdflib==7.6.0", "pyoxigraph==0.5.14"]
# ///
"""Make the two suites of W3C from a clone of https://github.com/w3c/rdf-tests.

    uv run scripts/update_w3c.py <clone> [<revision>]           write suites/w3c-rdf11-semantics and suites/w3c-rdf12-semantics
    uv run scripts/update_w3c.py <clone> [<revision>] --check   only compare, and fail if something differs

It reads committed files only. Without a revision it takes the one in sources/w3c.toml. Each file of W3C is copied byte for byte. Documents in
Turtle also get a version in N-Triples.
"""
from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tarfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

import pyoxigraph as ox

import suite_files
import turtle

SOURCE = suite_files.ROOT / 'sources/w3c.toml'
RDF = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#'
MF = 'http://www.w3.org/2001/sw/DataAccess/tests/test-manifest#'
COMMENT = 'http://www.w3.org/2000/01/rdf-schema#comment'
REPOSITORY = 'https://github.com/w3c/rdf-tests'
QUERY = f'''PREFIX mf: <{MF}> PREFIX rdf: <{RDF}> PREFIX rdft: <http://www.w3.org/ns/rdftest#>
SELECT * {{ ?manifest a mf:Manifest ; mf:entries/rdf:rest*/rdf:first ?test .
  ?test a ?type ; mf:name ?name ; mf:action ?action ; mf:result ?result ;
    mf:entailmentRegime ?regime ; mf:recognizedDatatypes ?known ; mf:unrecognizedDatatypes ?unknown
  OPTIONAL {{ ?test rdft:approval ?approval }} }}'''
KINDS = {('Positive', False): 'entails', ('Negative', False): 'not-entails',
         ('Positive', True): 'inconsistent', ('Negative', True): 'consistent'}


@dataclass(frozen=True)
class Part:
    """One of the two test suites in the repository."""
    rdf: str
    folder: str
    # The versions of RDF for which the results are right. scripts/check_results.py proves it for each.
    versions: tuple[str, ...]

    @property
    def name(self) -> str:
        return f'w3c-rdf{self.rdf.replace(".", "")}-semantics'

    @property
    def base(self) -> str:
        return f'https://w3c.github.io/rdf-tests/{self.folder}/'


PARTS = (Part('1.1', 'rdf/rdf11/rdf-mt', ('1.1', '1.2')), Part('1.2', 'rdf/rdf12/rdf-semantics', ('1.2',)))


class Clone:
    def __init__(self, folder: Path, revision: str) -> None:
        self.folder = folder
        self.commit = self.git('rev-parse', f'{revision}^{{commit}}').decode().strip()
        self.date = self.git('show', '-s', '--format=%cs', self.commit).decode().strip()

    def git(self, *arguments: str) -> bytes:
        return subprocess.run(['git', '-C', self.folder, *arguments], check=True, stdout=subprocess.PIPE).stdout

    def files(self, path: str) -> dict[str, bytes]:
        with tarfile.open(fileobj=io.BytesIO(self.git('archive', self.commit, path))) as archive:
            return {member.name.removeprefix(f'{path}/'): archive.extractfile(member).read()
                    for member in archive if member.isfile()}


class Tests:
    """A manifest and its files."""

    def __init__(self, part: Part, files: dict[str, bytes]) -> None:
        self.part, self.files = part, files
        self.store = ox.Store()
        # What the manifest says about each test. A test can have more than one comment; they stay in order.
        self.comments: dict[str, list[str]] = {}
        manifest = ox.parse(files['manifest.ttl'], format=ox.RdfFormat.TURTLE, base_iri=part.base + 'manifest.ttl')
        for fact in manifest:
            self.store.add(fact)
            if fact.predicate.value == COMMENT:
                self.comments.setdefault(fact.subject.value, []).append(' '.join(fact.object.value.split()))
        self.written: dict[str, bytes] = {}

    def items(self, node) -> list[str]:
        """The members of a list."""
        found = []
        while node.value != RDF + 'nil':
            first, = self.store.quads_for_pattern(node, ox.NamedNode(RDF + 'first'), None)
            rest, = self.store.quads_for_pattern(node, ox.NamedNode(RDF + 'rest'), None)
            found.append(first.object.value)
            node = rest.object
        return found

    def documents(self, case: str, name: str, address: str) -> list[dict]:
        source = address.removeprefix(self.part.base)
        content, base = self.files[source], self.part.base + source
        ending = Path(source).suffix
        path = f'cases/{case}/{name}{ending}'
        self.written[path] = content
        original = suite_files.document(
            name, path, {'.ttl': suite_files.TURTLE, '.nt': suite_files.NTRIPLES}[ending], base, content)
        if ending == '.nt':
            return [original]
        path = f'cases/{case}/{name}.derived.nt'
        self.written[path] = turtle.convert(content, base, self.part.rdf)
        derived = {'document': name, 'part': None, **turtle.tool(self.part.rdf)}
        return [original, suite_files.document(f'{name}-nt', path, suite_files.NTRIPLES, None, self.written[path], derived)]

    def cases(self) -> list[dict]:
        rows = list(self.store.query(QUERY))
        if len({row['test'] for row in rows}) != len(rows):
            raise ValueError('a test has two values for something')
        return [self.case(row) for row in rows]

    def case(self, row) -> dict:
        address = row['test'].value
        case = address.split('#')[1]
        known, unknown = self.items(row['known']), self.items(row['unknown'])
        if set(known) & set(unknown):
            raise ValueError(f'{case}: a datatype is both recognized and not')
        is_false = isinstance(row['result'], ox.Literal)
        if is_false and row['result'].value != 'false':
            raise ValueError(f'{case}: the result is {row["result"]}')
        kind = KINDS[row['type'].value.removeprefix(MF).removesuffix('EntailmentTest'), is_false]
        regime = row['regime'].value.lower()
        has_datatypes = regime != 'simple' or bool(known)
        profiles = suite_files.tokens(regime, list(self.part.versions), has_datatypes)
        documents = self.documents(case, 'premise', row['action'].value)
        if not is_false:
            documents += self.documents(case, 'goal', row['result'].value)
        is_approved = row['approval'] is not None and row['approval'].value.endswith('#Approved')
        return {'id': case, 'name': row['name'].value, 'iri': address, 'title': ' '.join(self.comments[address]),
                'origin': 'w3c-approved' if is_approved else 'w3c-draft', 'documents': documents, 'imports': [],
                'checks': [suite_files.check(case, kind, profiles, known if has_datatypes else None)]}


def main() -> int:
    source = tomllib.loads(SOURCE.read_text(encoding='utf-8'))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('clone', type=Path)
    parser.add_argument('revision', nargs='?', default=source['commit'])
    parser.add_argument('--check', action='store_true')
    options = parser.parse_args()
    clone = Clone(options.clone, options.revision)
    if (clone.commit, clone.date) != (source['commit'], source['date']):
        print(f'write this in {SOURCE.name} first:\ncommit = "{clone.commit}"\ndate = "{clone.date}"', file=sys.stderr)
        return 1
    licence = clone.files('rdf/rdf11/rdf-mt')['LICENSE']
    status = 0
    for part in PARTS:
        tests = Tests(part, clone.files(part.folder))
        cases = tests.cases()
        page = f'{REPOSITORY}/tree/{clone.commit}/{part.folder}'
        notice = (SOURCE.parent / 'w3c-notice.txt').read_text(encoding='utf-8')
        files = tests.written | {
            'LICENSE': licence,
            'NOTICE.txt': notice.format(rdf=part.rdf, page=page, date=clone.date, year=clone.date[:4]).encode(),
        }
        suite = {'id': part.name, 'title': f'Tests of the W3C for the semantics of RDF {part.rdf}', 'source': page,
                 'retrieved': source['retrieved'], 'licence': 'https://www.w3.org/Consortium/Legal/2008/03-bsd-license',
                 'archive': None}
        status |= suite_files.write(part.name, suite, cases, files, options.check)
    return status


if __name__ == '__main__':
    sys.exit(main())
