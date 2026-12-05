# pkgutils

## 7.0.2

- Retain directories owned by both installed and incoming manifests
  during upgrade removal, including mounted directories and empty
  package build directories. Apply incoming metadata unless protected
  by upgrade policy; continue to report genuine removal failures.
- Test directory identity across successful and failed upgrades.

## 7.0.1

### Package operations

- Require libpkgcore 8.x and legacy libpkgaudit 2.x; use library-owned
  shared or exclusive database sessions.
- Commit the installed manifest only after successful extraction.
  Failed mutations may still leave partial filesystem changes.
- Preserve obsolete protected files in the rejected tree during upgrades.
  A staging collision or cross-filesystem rename fails without replacing
  the saved object. Upgrade rejmerge before using this behavior.
- Apply INSTALL policy before recording ownership; reject an entirely
  excluded manifest.
- Restore the default root and select the default pkgadd configuration
  relative to an alternate root. Explicit configuration paths still work.
- Preserve filesystem, database and linker-cache errors over deferred
  termination requests. Preserve the first deferred signal and restore
  the original signal dispositions and mask.

### Build, tests and documentation

- Parameterize paths, version reporting and manual page metadata.
- Remove the obsolete internal build directory and unused rule parameter.
- Add root-local frontend lifecycle tests, including extraction and
  commit failures, ownership transfers and obsolete-file preservation.
- Exercise shared/static fallback builds and retain native sanitizer
  support; align Linux header dependencies on Alpine.
- Clarify signal, policy and partial-failure semantics in the manuals.

## 7.0.0

- Defer SIGHUP, SIGINT, SIGQUIT and SIGTERM during filesystem and
  database mutations in pkgadd and pkgrm. Signal handling remains a
  frontend responsibility, not a library side effect.
- Add regression tests for deferred termination and run them in CI.
- Configure unit tests through the Meson tests feature and align build
  options with the selected library link mode.
- Remove obsolete extra/flags-*.mk fragments and refine Meson defaults.
