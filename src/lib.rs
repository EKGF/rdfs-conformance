#![doc = include_str!("../README.md")]

mod embedded;
mod entailment;
mod regime;

/// The runner, and what a product implements.
pub use conformance_core;
pub use {
    entailment::EntailmentSuite,
    regime::{Regime, Version},
};
