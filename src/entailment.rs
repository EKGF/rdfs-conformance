//! The suites in this crate.

use {
    crate::{Regime, Version, embedded},
    conformance_core::{
        runner::Selection,
        suite::{Suite, SuiteError},
    },
};

/// A suite with questions about what follows from a graph, and whether a graph
/// contradicts itself.
#[derive(Debug, Clone)]
pub struct EntailmentSuite(Suite);

impl EntailmentSuite {
    /// The tests of the W3C for RDF 1.1. All of them hold for RDF 1.2 too.
    ///
    /// # Errors
    /// When its index is wrong, which the tests of this crate exclude.
    pub fn w3c_rdf11() -> Result<Self, SuiteError> {
        Suite::open_embedded(embedded::w3c_rdf11).map(Self)
    }

    /// The tests of the W3C for what is new in RDF 1.2.
    ///
    /// # Errors
    /// When its index is wrong, which the tests of this crate exclude.
    pub fn w3c_rdf12() -> Result<Self, SuiteError> {
        Suite::open_embedded(embedded::w3c_rdf12).map(Self)
    }

    /// Small cases of our own, for each rule of RDF and RDFS and for what the
    /// rules do not find.
    ///
    /// # Errors
    /// When its index is wrong, which the tests of this crate exclude.
    pub fn rules() -> Result<Self, SuiteError> {
        Suite::open_embedded(embedded::rules).map(Self)
    }

    /// The suite, for a selection of your own.
    #[must_use]
    pub const fn suite(&self) -> &Suite { &self.0 }

    /// The checks for a regime. Each selection gets its own table and report.
    #[must_use]
    pub fn checks(&self, regime: Regime, version: Version) -> Selection {
        Selection::new(&self.0, regime.profile(version).into())
    }
}
