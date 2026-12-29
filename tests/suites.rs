//! The suites in the crate are whole, and the selections have the right checks.

use {
    rdfs_conformance::{
        EntailmentSuite,
        Regime,
        Version,
        conformance_core::{
            Arguments,
            index::{
                CheckKind::{
                    self,
                    Consistent,
                    Entails,
                    Inconsistent,
                    NotEntails,
                },
                Index,
                MediaType,
            },
            judge::{Answer, Failure, Grade},
            product::{
                Asked,
                FactSink,
                Product,
                ProductIdentity,
                Question,
                Reply,
            },
            runner::{Runner, Selection},
        },
    },
    std::{
        collections::{BTreeMap, BTreeSet},
        path::Path,
    },
};

type Results = BTreeMap<(CheckKind, String), usize>;

/// Reads everything and finds nothing.
struct Nothing;

#[expect(clippy::unused_async_trait_impl, reason = "the trait asks for it")]
impl Product for Nothing {
    fn identity(&self) -> Option<ProductIdentity> { None }

    fn reads(&self, _: &MediaType) -> bool { true }

    async fn answer(&self, question: &Question, _: &mut FactSink) -> Reply {
        match question.asked {
            Asked::Consistency { .. } | Asked::Entailment { .. } => {
                Reply::Facts { contradiction: false }
            },
            _ => Answer::Unsupported("it only looks for facts".into()).into(),
        }
    }
}

/// The results of a product that finds nothing.
async fn results(selection: Selection) -> Results {
    // The runner always says what it does; here nobody has to read it.
    let log = selection.to_string().replace("::", "-");
    let log = Path::new(env!("CARGO_TARGET_TMPDIR"))
        .join(log)
        .with_extension("log");
    let arguments = Arguments {
        quiet: true,
        logfile: Some(log.to_string_lossy().into_owned()),
        ..Arguments::default()
    };
    let outcome = Runner::new(Nothing)
        .select(selection)
        .run(&arguments)
        .await
        .unwrap();
    let [result] = outcome.results() else {
        panic!("one selection has one result");
    };
    assert!(result.is_complete());
    let mut results = Results::new();
    for record in &result.records {
        let grade = record.result.grade().expect("the suite is not damaged");
        *results.entry((record.kind, grade.to_string())).or_default() += 1;
    }
    results
}

/// What such a product gets for these numbers of consistent, inconsistent,
/// entails and not-entails.
fn expected(numbers: [usize; 4]) -> Results {
    let nothing = Grade::PassedNothingFound.to_string();
    let failed = Grade::Failed(Failure::NothingFound).to_string();
    let kinds = [
        (Consistent, &nothing),
        (Inconsistent, &failed),
        (Entails, &failed),
        (NotEntails, &nothing),
    ];
    let all = kinds
        .into_iter()
        .zip(numbers)
        .filter(|(_, number)| *number > 0);
    all.map(|((kind, grade), number)| ((kind, grade.clone()), number))
        .collect()
}

async fn is_whole(suite: &EntailmentSuite, folder: &str, cases: usize) {
    let suite = suite.suite();
    suite.verify().await.unwrap();
    assert_eq!(suite.index().cases.len(), cases);
    let folder = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("suites")
        .join(folder);
    let index = std::fs::read(folder.join(Index::FILE_NAME)).unwrap();
    assert_eq!(suite.index().to_json().unwrap().as_bytes(), index);
    // No document is left over.
    let documents = suite.index().cases.iter().flat_map(|case| &case.documents);
    let named: BTreeSet<_> = documents
        .map(|document| folder.join(document.path.as_str()))
        .collect();
    let cases = std::fs::read_dir(folder.join("cases")).unwrap();
    let files =
        cases.flat_map(|case| std::fs::read_dir(case.unwrap().path()).unwrap());
    let found: BTreeSet<_> = files.map(|file| file.unwrap().path()).collect();
    assert_eq!(found, named);
    let unlisted: Vec<_> =
        suite.index().unlisted_profiles().into_iter().collect();
    assert!(unlisted.is_empty(), "{unlisted:?}");
}

#[tokio::test]
async fn the_suites_are_whole() {
    is_whole(
        &EntailmentSuite::w3c_rdf11().unwrap(),
        "w3c-rdf11-semantics",
        48,
    )
    .await;
    is_whole(
        &EntailmentSuite::w3c_rdf12().unwrap(),
        "w3c-rdf12-semantics",
        29,
    )
    .await;
    is_whole(
        &EntailmentSuite::rules().unwrap(),
        "rdfs-rules",
        149,
    )
    .await;
}

#[tokio::test]
async fn the_tests_for_rdf_1_1_hold_for_both_versions() {
    let suite = EntailmentSuite::w3c_rdf11().unwrap();
    for version in Version::ALL {
        let checks = |regime| results(suite.checks(regime, version));
        assert_eq!(
            checks(Regime::Simple).await,
            expected([0, 0, 1, 4])
        );
        assert_eq!(checks(Regime::Rdf).await, expected([0, 0, 10, 9]));
        assert_eq!(checks(Regime::Rdfs).await, expected([3, 7, 7, 7]));
    }
}

#[tokio::test]
async fn the_tests_for_rdf_1_2_are_only_for_that_version() {
    let suite = EntailmentSuite::w3c_rdf12().unwrap();
    let checks = |regime| results(suite.checks(regime, Version::Rdf12));
    assert_eq!(
        checks(Regime::Simple).await,
        expected([0, 0, 14, 4])
    );
    assert_eq!(
        checks(Regime::Datatypes).await,
        expected([0, 0, 1, 0])
    );
    assert_eq!(checks(Regime::Rdf).await, expected([0, 1, 3, 4]));
    assert_eq!(checks(Regime::Rdfs).await, expected([0, 0, 2, 0]));
}

/// Every check is in a selection, and says which datatypes are recognized if
/// its regime leaves that open.
#[test]
fn every_check_belongs_to_a_regime() {
    let suites = [
        EntailmentSuite::w3c_rdf11(),
        EntailmentSuite::w3c_rdf12(),
        EntailmentSuite::rules(),
    ];
    for suite in suites.map(Result::unwrap) {
        for check in suite
            .suite()
            .index()
            .cases
            .iter()
            .flat_map(|case| &case.checks)
        {
            let regimes = Regime::ALL.into_iter().filter(|regime| {
                Version::ALL.into_iter().any(|version| {
                    check.profiles.contains(&regime.profile(version).into())
                })
            });
            let regimes: Vec<_> = regimes.collect();
            let [regime] = regimes[..] else {
                panic!("{}: {regimes:?}", check.id);
            };
            assert_eq!(check.profiles, check.semantics, "{}", check.id);
            let has_datatypes = check.recognized_datatypes.is_some();
            assert_eq!(
                has_datatypes,
                regime != Regime::Simple,
                "{}",
                check.id
            );
        }
    }
}

#[tokio::test]
async fn the_rules_have_cases_for_both_versions() {
    let suite = EntailmentSuite::rules().unwrap();
    let checks = |regime, version| results(suite.checks(regime, version));
    let (old, new) = (Version::Rdf11, Version::Rdf12);
    assert_eq!(
        checks(Regime::Simple, old).await,
        expected([5, 0, 2, 3])
    );
    assert_eq!(
        checks(Regime::Simple, new).await,
        expected([5, 0, 2, 3])
    );
    assert_eq!(
        checks(Regime::Rdf, old).await,
        expected([43, 4, 27, 15])
    );
    assert_eq!(
        checks(Regime::Rdf, new).await,
        expected([50, 4, 33, 15])
    );
    assert_eq!(
        checks(Regime::Rdfs, old).await,
        expected([63, 5, 41, 18])
    );
    assert_eq!(
        checks(Regime::Rdfs, new).await,
        expected([83, 5, 55, 24])
    );
}
