# Public research version checks

[Workflow](../.github/workflows/replay.yml) · [Version and file locks](plan.json) · [Action runs](https://github.com/QingCaiA/ai4lean-evidence/actions/workflows/replay.yml)

The plan is a queue of 114 already public source selections in three maintenance tiers. Inclusion is not verification. Use a completed run, its exact framework commit, its per-project receipt and its source hashes to identify a result. The [first five cases](https://doi.org/10.5281/zenodo.25683495) remain separate.

Run one group using Python 3.11+ and the listed official Lean version on PATH. Use a fresh output path:

```sh
python3 -I -B -X utf8 batches/verify.py S03 --only R39 --out runs/example
```

The verifier fetches only public GitHub snapshots at fixed commits. All selected files must match the plan before compilation. Cross-project closures have a second repository and explicit file list. The GitHub source archive container can differ from the original release ZIP. The unit of comparison is the source path and its SHA-256. Third-party licenses and authorship remain with each upstream source.

Each runner starts with no project build cache. It obtains the pinned Mathlib packages where required, or accepts a local --packages directory. Identical modules can be reused only within the same job under a recursive key covering compiler identity, package locks, flags, module name, file hash and imported project keys. A copy is checked against the original object digest. Each project gets its own isolated directory and a new kernel replay. Logs give the counts built in this job and reused from preceding projects. External precompiled objects, toolchain and execution host remain trusted.

The checked scope is the listed Lean proof modules. Original audit scripts, standalone probes, unrelated experiments and paper claims are outside that scope. Project audit lists and selected public entries provide named coverage tests, in addition to replay of the whole selected logical inventory. Where an unambiguous historical count triple was extracted, check it too. R52 and R57 have a separate primary-library count check before comparing the extended inventory. Compilation uses warnings as errors. Every project tests rejection of a proof hole, a wrong type, a new axiom and a missing named target. Receipts include skipped implementation names, transitive axiom unions, object hashes and counts.

R39 here is the **conditional first version** with its R33 closure. This check does not verify the subsequent Hall–Paige integration or rebuild CFSG. R73 is the first version. Its second version was checked in the five-project pilot. Subdirectories in later joint releases represent distinct scopes. Counts include auxiliary declarations and shared modules. They do not measure mathematical novelty or independent human review.

Research directed by QingCaiA. OpenAI Codex implemented the compilation and audit workflow. These are automated checks by the project on hosted infrastructure.

Compatibility notes: the 4.19 batch adapter accounts for compiler-generated internal unsafe lambda stubs with both implementation stages. No logical declaration may refer to skipped names. For Lotto, replay in dependency order, retaining the kernel state while clearing per-module elaborator bookkeeping. Otherwise identically spelled private helper suffixes in different modules collide. The 348 input theorem entries include one identical repeated equation theorem, leaving 347 distinct theorem declarations.
