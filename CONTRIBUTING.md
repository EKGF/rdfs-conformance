# How to change this crate

You need Rust, Python 3.11 or later, and for the suites [uv](https://docs.astral.sh/uv/), Node.js and pnpm. The toolchain is in
`rust-toolchain.toml`.

## Until `conformance-core` and `conformance-profiles` are on crates.io

`Cargo.toml` asks crates.io for `conformance-core`, which needs `conformance-profiles`. Until they are published there, Cargo needs local
copies. Clone [both](https://github.com/EKGF) next to this folder, and write `.cargo/config.toml` here:

```toml
[patch.crates-io]
conformance-core.path = "../conformance-core"
conformance-profiles.path = "../conformance-profiles"
```

Git ignores the file, so it never gets into a commit or a package. Remove it after both releases.

## Test

```sh
cargo fmt --all --check
cargo clippy --lib --tests -- -D warnings
cargo test
python3 -B -m unittest discover -s scripts/tests
python3 -B scripts/check_results.py
grapharch build --offline --strict . --output output/grapharch
```

`cog install-hook commit-msg` makes Git check the message, the format and Clippy at every commit.

## The suites

Do not edit the files in `suites/`. Programs write them:

| Command | What it does |
| --- | --- |
| `uv run scripts/update_w3c.py <clone of w3c/rdf-tests>` | Writes the two suites of the W3C, from the commit in `sources/w3c.toml` |
| `uv run scripts/write_rules.py` | Writes `suites/rdfs-rules` from `sources/rdfs-rules/cases.toml` |
| `python3 scripts/check_results.py` | Proves the results from the text of the specification |
| `python3 scripts/check_results.py rdfs-rules` | The same for one suite, and says how much each case needs |
| `python3 scripts/compare_n3.py` | Compares the versions in N-Triples with what N3.js reads. First `pnpm --dir scripts/n3 install` |

The first two have the option `--check`: change nothing, and fail if something differs.

## Rules

- A case says what is right by the specification, and never what a product does.
- The text decides whether there is a case, never what a product can do. So never leave out a case because a product fails it, also if that product is ours.
- A case that says "it does not follow" gives the reason in its title.
- Never change a file of the W3C. If a test is wrong, add an erratum with evidence. First look at the issues of `w3c/rdf-tests`.
- Suites keep a checksum of each document. So Git never changes line ends here; see `.gitattributes`.

## Release

Nothing can be released while `Cargo.toml` has `publish = false`. That is the gate. With an open gate every push to `main` that passes CI becomes the next patch release.
An owner opens it once, in this order:

1. Release `conformance-core`. Wait until crates.io has it.
2. Here, on `main` and before the first push: remove `.cargo/config.toml`, and run `cargo update --workspace`. `Cargo.lock` now has the source and
   the checksum of both crates. Commit it. Then run `python3 scripts/test_package.py`, which refuses changes that aren't committed.
3. Make the repository `EKGF/rdfs-conformance`, push `main`, and set Pages to "GitHub Actions". Make the environments `github-pages` and
   `crates-io`, both only for `main`. Wait until CI passes.
4. On a branch: set `version = "0.0.1"` and `publish = ["crates-io"]`, run `cargo update --workspace`, and commit. Then run `cargo publish` with
   your own key, and push the tag `v0.0.1`.
5. On crates.io, add a trusted publisher: owner `EKGF`, repository `rdfs-conformance`, workflow `release.yml`, environment `crates-io`. Remove your key.
6. Merge the branch.
