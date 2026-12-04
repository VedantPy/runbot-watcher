# Changelog

All notable changes to this project are documented here. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.0] - 2026-12-04

### Added

- **Sync from runbot** button when no branch is watched: watches the bundles
  of your open (or draft) PRs on odoo/odoo and odoo/enterprise (new setting
  *Sync: GitHub login*) and of your local branches built on runbot in the last
  14 days (new setting *Sync: local git repos*).
- The page keeps a copy of the settings and branches in the browser, and
  restores it if the app starts without any (new install, lost config file).
- One-command install at the top of the README, demo GIF, MIT license,
  contributing guide, issue and PR templates, and CI.

### Changed

- Settings moved to a popup opened from the ⚙ icon in the top-right corner.
- Bundles are shown in two columns, newest push first, with a chip only for
  failed, warning or running builds.
- The release archive also contains `LICENSE` and `CHANGELOG.md`.

### Fixed

- The install command in the README pointed to a repository that does not
  exist.
- Notification failures (e.g. app started outside the desktop session) are now
  written to the log instead of being silently ignored.
- Long branch names wrap at dashes instead of in the middle of a word.

## [1.0.0] - 2026-12-04

### Added

- First release: watch runbot bundles, desktop notification and sound when
  they go red, orange or green, optional Discord alerts, git pre-push hook to
  watch pushed branches automatically, and a local web UI.

[Unreleased]: https://github.com/VedantPy/runbot-watcher/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/VedantPy/runbot-watcher/compare/v1...v1.1.0
[1.0.0]: https://github.com/VedantPy/runbot-watcher/releases/tag/v1
