//! Our conversions to N-Triples have the facts of the originals. Another
//! program made them, so the same mistake in both is not likely.

use {
    oxttl::TurtleParser,
    rdfs_conformance::{
        EntailmentSuite,
        conformance_core::{
            index::{CheckQuestion, Document},
            rdf::{
                Comparison,
                ComparisonLimit,
                FactReader,
                FactSet,
                FactSyntax,
            },
            suite::Suite,
        },
    },
    std::fmt::Write as _,
    tokio::io::{AsyncRead, AsyncReadExt},
};

fn suites() -> [EntailmentSuite; 3] {
    [
        EntailmentSuite::w3c_rdf11(),
        EntailmentSuite::w3c_rdf12(),
        EntailmentSuite::rules(),
    ]
    .map(Result::unwrap)
}

async fn facts(source: impl AsyncRead + Unpin) -> FactSet {
    let mut reader = FactReader::new(source, FactSyntax::NTriples);
    let mut facts = FactSet::new(ComparisonLimit::default());
    while let Some(fact) = reader.next().await.unwrap() {
        facts.insert(fact).unwrap();
    }
    facts
}

async fn read_again(suite: &Suite, original: &Document) -> String {
    let mut text = Vec::new();
    suite
        .open(original)
        .await
        .unwrap()
        .read_to_end(&mut text)
        .await
        .unwrap();
    let base = original
        .base
        .as_ref()
        .expect("every original has an address");
    let parser = TurtleParser::new().with_base_iri(base.as_str()).unwrap();
    let mut lines = String::new();
    for triple in parser.for_slice(&text) {
        writeln!(lines, "{} .", triple.unwrap()).unwrap();
    }
    lines
}

#[tokio::test]
async fn every_conversion_has_the_facts_of_its_original() {
    let (mut count, mut wrong) = (0, Vec::new());
    for suite in &suites() {
        let suite = suite.suite();
        for case in &suite.index().cases {
            for document in &case.documents {
                let Some(from) = &document.derived_from else {
                    continue;
                };
                let original = case.document(&from.document).unwrap();
                let expected =
                    facts(read_again(suite, original).await.as_bytes()).await;
                let ours = facts(suite.open(document).await.unwrap()).await;
                let result = expected.compare(&ours).unwrap();
                if result != Comparison::Same {
                    wrong.push(format!("{}: {result:?}", document.path));
                }
                count += 1;
            }
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
    assert_eq!(count, 99);
}

/// Without a version in N-Triples a product that gives facts would get
/// "unsupported".
#[test]
fn every_goal_can_be_compared_with_facts() {
    for suite in &suites() {
        for case in &suite.suite().index().cases {
            for check in &case.checks {
                if let CheckQuestion::Entails { goal, .. } |
                CheckQuestion::NotEntails { goal, .. } = &check.question
                {
                    assert!(
                        case.as_facts(&goal.normative).is_some(),
                        "{}",
                        check.id
                    );
                }
            }
        }
    }
}
