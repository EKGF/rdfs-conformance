---
title: RDFS conformance
nav_order: 1
permalink: /
description: Conformance suites for RDF and RDFS entailment, with the tests of the W3C and a case for each rule.
---

# Does your product draw the right conclusions?

If every baker is a person and Ada is a baker, then Ada is a person. **RDFS** is the W3C's standard for conclusions of
that sort. This repository has questions about them, with the right answers, so that you can test a product.

| Suite | What it has | Where it comes from |
| --- | --- | --- |
| `w3c-rdf11-semantics` | 48 tests for RDF 1.1 | [The W3C's tests](w3c.md) |
| `w3c-rdf12-semantics` | 29 tests for what is new in the draft of RDF 1.2 | [The W3C's tests](w3c.md) |
| `rdfs-rules` | 126 cases for each rule, for what the rules do not find, and for what does not follow | [Our own](cases.md) |

A product in Rust uses the crate `rdfs-conformance`; [its documentation](https://docs.rs/rdfs-conformance) has an example. For products in
other languages, [`conformance-core`](https://ekgf.org/conformance-core/) has a protocol. It reads the same folders.

## The levels of meaning

| Level | What it adds |
| --- | --- |
| Simple | Only what the graph says. A *blank node*, a thing without a name, means "something" |
| Datatypes | The values of literals, such as numbers |
| RDF | The words of RDF. What stands between a subject and a value is a property |
| RDFS | Classes, subclasses, domain and range |

Every check names the level, the versions of RDF for which its answer is right, and the datatypes that count.
