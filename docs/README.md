# Project docs

Design notes for the current extension-runtime architecture.

## Read this first (contributors / AI)

1. [extensions.md](extensions.md) — how extensions load and how core/extension responsibilities split.
2. [extension-starter.md](extension-starter.md) — **start here to build a new extension** (copy-paste template + step-by-step "hello extension").
3. [extension-api.md](extension-api.md) — stable SDK surface (`eiga_cli.api`).
4. [extension-manifest.md](extension-manifest.md) — `eiga-extension.json` schema.
5. [extension-distribution.md](extension-distribution.md) — installing/updating extensions (no more hand-editing paths).
6. Real reference extensions: [`eiga-extensions`](https://github.com/HaimiyaKurotsuki/eiga-extensions) (`moviesda` = simplest, `yts` = most complex). Local checkout in this workspace: `/home/karthi/Projects/eiga-extensions`.

## Runtime docs

- [architecture.md](architecture.md) — runtime modules and flow
- [cli.md](cli.md) — global CLI + extension command model
- [extensions.md](extensions.md) — using and writing extensions
- [extension-starter.md](extension-starter.md) — starter template and authoring guide
- [extension-api.md](extension-api.md) — SDK surface (`eiga_cli.api`)
- [extension-manifest.md](extension-manifest.md) — manifest schema
- [extension-distribution.md](extension-distribution.md) — installing, updating and removing extensions
- [configuration.md](configuration.md) — core config v2
- [verification.md](verification.md) — offline checks and smoke commands
- [manual-verification.md](manual-verification.md) — manual playback/build checks (maintainer)
- [maintainer-live-test-checklist.md](maintainer-live-test-checklist.md) — post-refactor maintainer live checklist (no live tests in automation)
- [migration.md](migration.md) — old flags/config -> new extension model
- [release-notes.md](release-notes.md) — release notes draft (breaking changes)
- [open-questions.md](open-questions.md) — remaining work / decisions

## Historical / legacy

These files are kept for context and do **not** describe current behavior:

- [extension-runtime-refactor-plan.md](extension-runtime-refactor-plan.md) — implemented refactor plan and decision record.
- [providers.md](providers.md) — legacy "provider" naming; the current unit is an extension.

For the `src/*` import shims, see [migration.md](migration.md#legacy-import-shims) and [`src/README.md`](../src/README.md).
