---
title: The tests of the W3C
nav_order: 2
permalink: /w3c/
description: How the W3C's tests for RDF 1.1 and RDF 1.2 semantics became suites, and what we found when we checked them.
---

# The tests of the W3C

The two suites come from [w3c/rdf-tests](https://github.com/w3c/rdf-tests), from one commit. `sources/w3c.toml` names it. Each file is an exact
copy. We added an index, and a version in N-Triples of each file in Turtle.

## How the words match

| In the manifest | In the index |
| --- | --- |
| Positive test with a graph as result | `entails` |
| Negative test with a graph as result | `not-entails` |
| Positive test with the result "false" | `inconsistent` |
| Negative test with the result "false" | `consistent` |
| `mf:recognizedDatatypes` | `recognized_datatypes` |
| `mf:unrecognizedDatatypes` | Nothing. The index means *exactly* the recognized ones, which says the same |
| Regime "simple" with datatypes | The profile `d-entailment`. It is one test, `opaque-literal` |

The W3C approved most tests for RDF 1.1. Nine of them came later and have no status, and neither have those for RDF 1.2. The index calls these
`w3c-draft`.

Four tests are in the files, but not in the lists of the W3C, and so not here. Three of RDF 1.1 were withdrawn or double:
`datatypes-intensional-xsd-integer-string-incompatible`, `xmlsch-02-whitespace-facet-3` and `pfps-10-non-well-formed-literal-1`. One of RDF 1.2, `opaque-iri`, needs
more than RDFS.

## Are the answers right?

Yes, we found no wrong answer. We compared each test with the text of the specifications, and `scripts/check_results.py` proves the positive ones from the rules and
conditions there. The tests for RDF 1.1 have the same answers under RDF 1.2, so they are in both.

There are some small flaws. They change no answer, so the index has no errata:

- `xmlsch-02-whitespace-facet-4` asks the same as `xmlsch-02-whitespace-facet-2`.
- `statement-entailment-test004` says that it is about RDFS, but its regime is RDF. So it asks the same as `statement-entailment-test002`.
- `rdfs-domain-and-range-intensionality-range` and `-domain` have the word `rdfs:Property`, which does not exist. It should be `rdf:Property`.
- `same-bnode-same-triple-term` and `json-array-ordered` have another name in the manifest than in their address. The index has the address as
  `id` and the other as `name`.

## Language tags

In RDF 1.2 the case of a language tag is no part of a literal: `"x"@en-US` and `"x"@en-us` are the same. The program that converts these files writes small letters.
For RDF 1.1 the text of the tag stays as it is.
