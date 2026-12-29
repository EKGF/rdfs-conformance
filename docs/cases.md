---
title: The cases for the rules
nav_order: 3
permalink: /cases/
description: What the suite rdfs-rules asks, why the rules of RDFS do not find everything, and how the answers are proved.
---

# The cases for the rules

The suite `rdfs-rules` has small graphs with one question each. The start of the name says what a case is about:

| Name starts with | What it asks |
| --- | --- |
| `rdfD1`, `rdfs9` and so on | One rule of the specification. Without that rule the answer is not found |
| `together-` | Some rules, one after the other |
| `axioms-` | Facts that hold in every graph |
| `blank-` | Things without a name |
| `not-` | Something that looks as if it follows, but does not. The title says why |
| `beyond-` | What the rules do not find, although it follows |
| `value-` | What the literals stand for, such as `"07"` and `"7"` |
| `datatype-` | Datatypes as classes, such as a whole number that is also a truth value |
| `few-` | Things that can have only a few values, so that one can try each |

A few notes about the cases with `value-`:

- **Datatypes:** A product chooses which datatypes it recognizes. So each check names them, and then the specification says what their values are.
  A product that does not recognize one can answer "unsupported".
- **The same value, not only an equal one:** One moment with two time zone offsets is equal, but it is two values. `NaN` is the other way
  around: it is not equal to itself, but it is one value.
- **RDF 1.1 and RDF 1.2:** They differ in the characters that a text can have. RDF 1.1 refers to XML 1.0, and RDF 1.2 to XML 1.1. The
  character U+0001 is only allowed in the second one, and U+0000 in none.

Each case with a goal also asks whether its premise is free of contradictions. From a contradiction follows everything, so a product that sees one
everywhere would pass without this.

## Why the rules are not enough

The specification defines *meaning*, and then lists rules that follow from it. It says itself that the rules do not find everything. There are three reasons.

**RDF cannot write everything down.** A literal can't be a subject, and a blank node can't be a property. So a rule can have a right conclusion that no fact can
state, and what would follow from it is lost:

```turtle
ex:worksFor rdfs:subPropertyOf _:p .
_:p         rdfs:domain        ex:Person .
ex:ada      ex:worksFor        ex:bakery .   # so Ada is a person
```

A product finds it if it works with such facts inside, and leaves them out at the end.

**Datatypes know more than the rules.** Nothing is both a whole number and a truth value. The rules say nothing about it. A product has to know it for each pair of
datatypes that it recognizes.

**Some things have only a few values.** If a graph says that `ex:x` has the property `ex:p` with the values true and false, and that `ex:v` is a truth value, then `ex:x` has
`ex:p` with the value `ex:v`, whichever it is. To see that, one has to try each value.

So a product that fails the cases with `beyond-`, `value-`, `datatype-` or `few-` can still follow all the rules. Say in your list of known failures which of the three it is.

## The appendix of the draft

Appendix A of RDF 1.2 Semantics describes a procedure that is meant to find everything if only the required datatypes count. It is not a binding part. Read literally, two
cases go wrong with it:

- `beyond-triple-term-not-its-own-proof`: the procedure calls each term of the *goal* a resource. If that includes a triple term, its predicate becomes a property, only because
  somebody asked. Then something follows that does not.
- `beyond-proposition-about-a-proposition`: the procedure applies the rule Grdfs14 once. This goal needs it twice.

## Where the answers come from

From the specifications, and not from a product. `sources/rdfs-rules` has their axioms and rules as text. `scripts/check_results.py` uses these and the definitions of the
datatypes, and nothing else. It works in four steps: the plain rules, the rules with everything as subject or property, the values of literals, and trying each value. For
each case, `cases.toml` says which step finds it first, and the program compares that.

The choice of the cases never comes from a product either: **the text decides whether there is a case, never what a product can do.** If the
text settles an answer, a case belongs here, also if no product that we know passes it. A product that fails it can say so in its list of
known failures, with the reason. If the text leaves the answer open, there is no case, also if all products agree.

For the cases about values there is a second way: `scripts/tests/test_value_cases.py` compares most of them with what Python's own library makes
of the same texts. It also builds a mistake into the proof for each of them, such as rounding twice, and shows that the case finds it.

For "entails" and "inconsistent" that is a proof. For the other two it only says that nothing was found, and the title gives the reason.

RDFS-Plus is not here. Several products have rules with that name, but no specification says what they are.
