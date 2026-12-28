//! The files of the suites. `build.rs` makes the tables.

use std::borrow::Cow;

include!(concat!(env!("OUT_DIR"), "/suites.rs"));

pub(crate) fn w3c_rdf11(path: &str) -> Option<Cow<'static, [u8]>> {
    find(&W3C_RDF11, path)
}

pub(crate) fn w3c_rdf12(path: &str) -> Option<Cow<'static, [u8]>> {
    find(&W3C_RDF12, path)
}

pub(crate) fn rules(path: &str) -> Option<Cow<'static, [u8]>> {
    find(&RULES, path)
}

fn find(
    files: &[(&str, &'static [u8])],
    path: &str,
) -> Option<Cow<'static, [u8]>> {
    let at = files.binary_search_by_key(&path, |(name, _)| name).ok()?;
    Some(Cow::Borrowed(files[at].1))
}
