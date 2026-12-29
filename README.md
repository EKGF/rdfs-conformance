# rdfs-conformance

**Test whether your product draws the right conclusions from RDF and RDFS: with the tests of the W3C, and with small cases for
each rule.**

If every baker is a person and Ada is a baker, then Ada is a person. RDFS is the W3C's standard for conclusions of that sort. This crate
has questions such as "does this follow from that?" and "is there a contradiction in this?", with the right answers. You
connect your product through one trait of [`conformance-core`](https://github.com/EKGF/conformance-core). It asks the questions, judges
the answers and shows the results.

Your product depends on this crate, as a development dependency. This crate depends on no reader or reasoner.

## The suites

| Suite | What it has |
| --- | --- |
| `EntailmentSuite::w3c_rdf11()` | The 48 tests of the W3C for RDF 1.1. Their results are right for RDF 1.2 too |
| `EntailmentSuite::w3c_rdf12()` | The 29 tests of the W3C for what is new in the draft of RDF 1.2, mostly triple terms |
| `EntailmentSuite::rules()` | 149 cases of our own: each rule, what the rules do not find, and what does not follow |

`checks(regime, version)` selects the checks for one level of meaning:

| `Regime` | What counts |
| --- | --- |
| `Simple` | Only what the graph says. A blank node means "something" |
| `Datatypes` | The same, and the values of datatypes. Only one check has this |
| `Rdf` | The values of datatypes, and the words of RDF |
| `Rdfs` | The same, and the words of RDFS: classes, domains, ranges and so on |

## Connect your product

Put this in `tests/rdfs.rs`, and `harness = false` for that test in `Cargo.toml`:

```rust,no_run
use rdfs_conformance::conformance_core::{
    index::MediaType,
    judge::Answer,
    product::{Asked, FactSink, Product, ProductIdentity, Question, Reply},
    runner::Runner,
};
use rdfs_conformance::{EntailmentSuite, Regime, Version};
use std::process::ExitCode;

struct MyRules;

impl Product for MyRules {
    fn identity(&self) -> Option<ProductIdentity> {
        Some(ProductIdentity { name: "my-rules".into(), version: "1.0.0".into(), iri: None })
    }

    fn reads(&self, media_type: &MediaType) -> bool {
        ["text/turtle", "application/n-triples"].contains(&media_type.as_str())
    }

    async fn answer(&self, question: &Question, facts: &mut FactSink) -> Reply {
        if question.recognized_datatypes.as_ref().is_some_and(|datatypes| !datatypes.is_empty()) {
            return Answer::Unsupported("it knows only the required datatypes".into()).into();
        }
        let (Asked::Consistency { premise } | Asked::Entailment { premise, .. }) = &question.asked
        else {
            return Answer::Unsupported("it only applies rules".into()).into();
        };
        // Read the premise. Send its facts, and all that follow, in N-Quads.
        let _document = premise.open().await.expect("the suite is not damaged");
        facts.send_all("<urn:a> <urn:p> <urn:b> .\n".as_bytes()).await.expect("the facts are right");
        Reply::Facts { contradiction: false }
    }
}

#[tokio::main]
async fn main() -> ExitCode {
    let w3c = EntailmentSuite::w3c_rdf11().expect("the suite is in the crate");
    let rules = EntailmentSuite::rules().expect("the suite is in the crate");
    Runner::new(MyRules)
        .select(w3c.checks(Regime::Rdfs, Version::Rdf11))
        .select(rules.checks(Regime::Rdfs, Version::Rdf11))
        .main()
        .await
}
```

`cargo test --test rdfs` then has a test for each check.

A product that proves things looks at the goal in `Asked::Entailment` and returns an answer, such as `Answer::Proved`. That is the better
way here, for two reasons:

- **There are endless facts.** `rdf:_1`, `rdf:_2` and so on are all properties. Which of them matter depends on the goal.
- **One value has many texts.** If `"07"` is there, `"7"` follows, and so does `"007"`. Facts are compared by their text.

## Which datatypes does your product know?

`Question::recognized_datatypes` lists the datatypes that count in a check, besides those that the standard always requires. The
answer can depend on it: with `xsd:integer` a graph with `"x"^^xsd:integer` contradicts itself, and without it nothing is wrong.

If your product always knows the same set *F*, and the check asks for the set *D*, some answers are still safe:

- "entails" and "inconsistent", if *F* is a part of *D*;
- "does not entail" and "consistent", if *D* is a part of *F*.

In all other cases return `Answer::Unsupported`.

## What the results say

The table has a row for each kind of check, and never one total. A product that does nothing already passes every check where
there is nothing to find. Those are in a column of their own.

A product that applies the rules as the specification lists them does not find everything. The cases of `rules()` whose names start with
`beyond-`, `value-`, `datatype-` and `few-` show where, and their titles say why. More about that is in
[the cases for the rules](https://ekgf.org/rdfs-conformance/cases/).

## Licence

- **The code and our own cases:** [MIT](https://github.com/EKGF/rdfs-conformance/blob/main/LICENSE).
- **The texts: this page, `CONTRIBUTING.md` and the pages in `docs/`:** [CC BY-SA 4.0](https://github.com/EKGF/rdfs-conformance/blob/main/LICENSE-CC-BY-SA-4.0.txt). The examples of code in them are MIT too, so
  you can copy them into your product.
- **The tests of the W3C and the files made from them:** the W3C 3-clause BSD License. See `NOTICE.txt` and `LICENSE` in their folders in `suites/`.
