// Reads Turtle files with N3.js and writes their facts as JSON, one line for each file. An argument is a base address, "=" and a path.
import { readFileSync } from 'node:fs';
import { Parser } from 'n3';

function term(value) {
  switch (value.termType) {
    case 'NamedNode': return ['iri', value.value];
    case 'BlankNode': return ['blank', value.value];
    case 'Literal':
      return ['literal', value.value, value.datatype.value, value.language || null, value.direction || null];
    case 'Quad': return ['triple', term(value.subject), term(value.predicate), term(value.object)];
    default: throw new Error(`no place for ${value.termType}`);
  }
}

for (const argument of process.argv.slice(2)) {
  const [, baseIRI, path] = /^(.*?)=(.*)$/.exec(argument);
  const facts = new Parser({ baseIRI, format: 'text/turtle' }).parse(readFileSync(path, 'utf-8'));
  console.log(JSON.stringify(facts.map((fact) => [fact.subject, fact.predicate, fact.object].map(term))));
}
