# Project docs

Design notes for the current extension-runtime architecture.

## Current docs

- [installation.md](installation.md) — install channels, support matrix, self-update/uninstall, and troubleshooting.
- [extensions.md](extensions.md) — how extensions load and how core/extension responsibilities split.
- [extension-starter.md](extension-starter.md) — **start here to build a new extension** (copy-paste template + step-by-step "hello extension").
- [extension-api.md](extension-api.md) — stable SDK surface (`eiga_cli.api`).
- [extension-manifest.md](extension-manifest.md) — `eiga-extension.json` schema.
- [extension-distribution.md](extension-distribution.md) — installing, updating and removing extensions.
- [architecture.md](architecture.md) — runtime modules and flow.
- [cli.md](cli.md) — global CLI + extension command model.
- [configuration.md](configuration.md) — core config v2.
- [verification.md](verification.md) — offline checks and smoke commands.
- [manual-verification.md](manual-verification.md) — maintainer manual playback/build checklist.
- [migration.md](migration.md) — old flags/config -> new extension model.
- [release-notes.md](release-notes.md) — release notes draft (breaking changes).
- [open-questions.md](open-questions.md) — remaining work / decisions.

Real reference extensions: [`eiga-extensions`](https://github.com/HaimiyaKurotsuki/eiga-extensions) (`moviesda` = simplest, `yts` = most complex). Local checkout in this workspace: `/home/karthi/Projects/eiga-extensions`.

## Historical / legacy

Old planning notes and the legacy "provider" naming page were removed; both remain in git history. For old flags/config, see [migration.md](migration.md). For the `src/*` import shims removed in 0.8.0, see [migration.md](migration.md#legacy-import-shims-removed-in-080).
