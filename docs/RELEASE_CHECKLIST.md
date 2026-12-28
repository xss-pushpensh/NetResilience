# Release Checklist

## Code and tests

- [ ] Review the current default-branch diff.
- [ ] Run python -m pip check.
- [ ] Run the complete pytest suite on a clean supported Linux environment.
- [ ] Confirm CLI entry points and help output.
- [ ] Check that no generated reports, credentials, captures or local environment files are committed.

## Phase 7 safety

- [ ] Confirm existing root qdiscs are not overwritten.
- [ ] Confirm cleanup only removes a root qdisc identified as NetEm.
- [ ] Review behavior when tc apply partially succeeds or cleanup fails.
- [ ] Perform live tests only on a dedicated disposable interface.
- [ ] Confirm interface state is restored after each controlled experiment.

## Phase 9 scientific reporting

- [ ] Confirm sent/received and baseline/impaired values remain distinct.
- [ ] Confirm different source reports remain separate.
- [ ] Inspect CSV, HTML, SVG and JSON outputs for source labels and correct units.
- [ ] Document host, topology, algorithm, configuration, sample count and limitations.
- [ ] Avoid causal or statistical-significance claims unsupported by the design.

## Documentation and packaging

- [ ] Verify installation steps on a clean Kali/Debian/Ubuntu environment.
- [ ] Verify README links and CLI examples against actual --help output.
- [ ] Confirm license and package metadata.
- [ ] Update version and changelog before a tagged release.
- [ ] Record exact test evidence and release revision.

A checklist item must not be marked complete until its evidence has been collected.
