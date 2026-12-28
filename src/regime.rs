//! What counts as following from a graph.

use conformance_core::profile::Profile;

/// A version of the standard.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Version {
    /// RDF 1.1, of 2014.
    Rdf11,
    /// RDF 1.2, which is still a draft. It has triple terms.
    Rdf12,
}

impl Version {
    /// Both.
    pub const ALL: [Self; 2] = [Self::Rdf11, Self::Rdf12];
}

/// An entailment regime: how much meaning the words of a graph have.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Regime {
    /// No meaning. Only blank nodes stand for something else.
    Simple,
    /// The same, and the values of datatypes.
    Datatypes,
    /// The values of datatypes and the words of RDF.
    Rdf,
    /// The same, and the words of RDFS: classes, domains, ranges and so on.
    Rdfs,
}

impl Regime {
    /// All of them.
    pub const ALL: [Self; 4] =
        [Self::Simple, Self::Datatypes, Self::Rdf, Self::Rdfs];

    /// The profile in the list of profiles. [`Self::Datatypes`] has one for
    /// both versions.
    #[must_use]
    pub const fn profile(self, version: Version) -> Profile {
        match (self, version) {
            (Self::Simple, Version::Rdf11) => Profile::RDF11_SIMPLE_ENTAILMENT,
            (Self::Simple, Version::Rdf12) => Profile::RDF12_SIMPLE_ENTAILMENT,
            (Self::Datatypes, _) => Profile::D_ENTAILMENT,
            (Self::Rdf, Version::Rdf11) => Profile::RDF11_RDF_ENTAILMENT,
            (Self::Rdf, Version::Rdf12) => Profile::RDF12_RDF_ENTAILMENT,
            (Self::Rdfs, Version::Rdf11) => Profile::RDFS11,
            (Self::Rdfs, Version::Rdf12) => Profile::RDFS12,
        }
    }
}
