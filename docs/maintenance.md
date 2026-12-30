# Maintain the field guide

[Repository policy](../AGENTS.md) applies even without a documentation request. Start from the [router](README.md), follow the relevant task or index and compare claims against mappings, actual callers, fixtures and history. App READMEs own detailed installation; link them instead of copying procedures.

Before committing or finishing:

1. Inspect `git status --short`, `git diff` and `git diff --cached`, including new files and the full branch change when relevant. Trace both the smallest package and owner bundles. Review architecture, internal and public contracts, domain behavior, data formats, configuration, dependencies, generated state, operational procedures, development and test workflows, troubleshooting, limitations and decisions.
2. If any durable answer changes, correct the canonical page in the same change. Update [names](entities.md), [symptoms](symptoms.md), router and inbound references for added, moved, renamed or removed concepts. Preserve valuable history with hashes, mark superseded behavior, and separate proposals or pending PRs from current procedures. Never paste secrets, private logs or machine-specific values.
3. Stage intended new files, run `make check-docs` from the root (Python 3.12+, Git), then [relevant tests](development.md). Review staged content and follow one realistic route manually. No durable impact means no artificial edit.

[Checker](../tools/check_docs.py) uses indexed names and working files. It checks required entry points and the agent link to the hub, simple relative inline links from `AGENTS.md` and `docs/**/*.md`, reachability from the hub, and simple ATX heading fragments within those pages. Use unique plain headings and explicit Markdown filenames. It is not a Markdown parser: avoid complex URLs, duplicate slugs, reference links and HTML for navigation. External URLs, component README anchors, semantics and runtime behavior require review. [Tests](../tests/test_docs.py) use disposable files.

For periodic audits, compare `git log --oneline -- .dotter scripts tests .github` with documented flows, sample a failure and an upgrade from the hub, and consolidate competing explanations. Distinguish observed failures from inferred risks.
