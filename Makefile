export PYTHONDONTWRITEBYTECODE := 1

.PHONY: precommit install-precommit uninstall-precommit snapshot-arch

precommit:
	@./scripts/reject-yandex-oauth.sh

install-precommit:
	@./scripts/precommit-hook.sh install

uninstall-precommit:
	@./scripts/precommit-hook.sh uninstall

snapshot-arch:
	@./scripts/backup-packages.sh

.PHONY: fingerprint-install fingerprint-uninstall

fingerprint-install:
	@./fingerprint/install.sh

fingerprint-uninstall:
	@./fingerprint/uninstall.sh

.PHONY: test-agent-settings

test-agent-settings:
	$(PYTHON) -m unittest discover -s tests -p 'test_agent_settings.py'

.PHONY: test-session-migration

test-session-migration:
	$(PYTHON) -m unittest discover -s tests -p 'test_session_migration.py'

.PHONY: test-session-migration-smoke

test-session-migration-smoke:
	$(PYTHON) migration/tmux-antex/smoke-test.py

.PHONY: test-kit-aisuite

test-kit-aisuite:
	$(PYTHON) -m unittest discover -s tests -p 'test_kit_aisuite.py'

.PHONY: test-macos-deploy

test-macos-deploy:
	$(PYTHON) -m unittest discover -s tests -p 'test_macos_deploy.py'

.PHONY: test-arcadia-mcp

test-arcadia-mcp:
	$(PYTHON) -m unittest discover -s tests -p 'test_arcadia_mcp_gate.py'

PYTHON ?= python3
.PHONY: doctor test test-integration

doctor:
	@$(PYTHON) scripts/doctor.py

test:
	@set -eu; home=$$(mktemp -d); trap 'rm -rf "$$home"' EXIT; \
	  export HOME="$$home" XDG_CONFIG_HOME="$$home/.config" XDG_STATE_HOME="$$home/.local/state" XDG_CACHE_HOME="$$home/.cache"; \
	  $(PYTHON) -m unittest discover -s tests -v; \
	  node --test tests/*.test.mjs

test-integration: doctor test
	@$(MAKE) test-session-migration-smoke

# Offline: review the fetched upstream before changing any live symlinks.
.PHONY: updates check-links
check-links:
	@$(PYTHON) tools/check-links.py

updates:
	@$(PYTHON) tools/dotfiles-updates.py
	@$(PYTHON) tools/check-links.py

# Fast cross-platform checks; unlike discovery, fail if the required tools are missing.
.PHONY: test-portable
test-portable:
	@set -eu; for tool in zsh tmux dotter; do command -v "$$tool" >/dev/null || { echo "Missing $$tool" >&2; exit 1; }; done; \
	  home=$$(mktemp -d); trap 'rm -rf "$$home"' EXIT; \
	  export HOME="$$home" XDG_CONFIG_HOME="$$home/.config" XDG_STATE_HOME="$$home/.local/state" XDG_CACHE_HOME="$$home/.cache"; \
	  $(PYTHON) -B -m unittest -v tests/test_portable_profiles.py tests/test_dotter_profiles.py tests/test_preview.py \
	    tests/test_terminal_modules.py tests/test_linked_helpers.py tests/test_zsh.py tests/test_macos_deploy.py tests/test_portable_paths.py

.PHONY: check-docs
check-docs:
	$(PYTHON) tools/check_docs.py
	$(PYTHON) -m unittest discover -s tests -p test_docs.py
