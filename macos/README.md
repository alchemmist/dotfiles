# Restore the Mac setup

These are **owner** profiles. Even `macos-personal` includes the author’s Git and SSH settings. To share only selected apps on a Mac and Linux, use the [sync guide](../docs/sync.md) instead.

Clone recursively (including Neovim). Install Homebrew, Python 3 and Dotter
(tested with 0.13.5). From the repository root, choose **one** preset. Back up
any existing `.dotter/local.toml` and destinations first. Switching packages can
remove files managed by the previous Dotter deployment.

Both Mac profiles link [oneplus](../mobile/oneplus/README.md#mac-bridge) and install its Mac dependencies. Pairing and phone setup remain explicit.

### Personal Mac — no corporate access

```sh
cp .dotter/macos-personal.toml .dotter/local.toml
scripts/bootstrap-macos.zsh personal preflight
dotter --dry-run deploy
dotter deploy
```

This selects `desktop-macos` (including `base`): shell and desktop files,
Karabiner, GitHub CLI, Graphite, Fish and container preferences. The hooks
install missing Homebrew packages from `macos/Brewfile` (skipping macFUSE),
merge Cursor attribution, enable the Finder sidebar and register Hammerspoon
and Syncthing. No agent settings, skills, Nightnode, Arcadia, corporate
credentials, Stefania or KIT are required. For just portable files without
bootstrap, use `packages = ["base"]` in `.dotter/local.toml` instead.

### Full Mac — existing work and homelab restore

The existing `packages = ["macos"]` remains the full preset. Install Antex,
Arc and Skotty separately, authenticate, approve macFUSE, mount `~/arcadia`
(including Stefania and executable `ya`) and restore private data below. The
bootstrap reads the two private shell files for **work only**. Provide a nonblank
`IDP_MCP_TOKEN` or a valid `~/.mcp/token` (user-owned regular file, mode `0600`;
no links). The installer fixes permissions and writes replacements atomically.

```sh
cp .dotter/macos.toml .dotter/local.toml
scripts/bootstrap-macos.zsh work preflight
dotter --dry-run deploy
dotter deploy
```

This adds OpenCode and plugins, agent settings, a standalone Python 3.12
environment, Stefania skills and MCP client, KIT, Arcadia and Nightnode. The
pre-deploy hook checks prerequisites before deployment. `Completed:` lines
identify finished steps if a later command fails; fix the error and rerun.
Deployment is not a transaction. Keep preview output private (it can include
secrets), and avoid `--force`. Dry-run skips hook execution and may lack
first-run generated templates; it does not replace the preflight.

### Custom profiles

Dotter resolves packages and dependencies for both hooks, including with
`dotter -l <preset> deploy`. Do not run `.dotter/*.sh` as standalone scripts.

- `desktop-linux` (`linux`, `.dotter/linux.toml`) includes `base`, not Mac or agent files.
- `agents` adds Pi preferences, Antex/Codex/Claude settings and shared skills.
  Review the tracked provider, permission and hook settings before opting in.
- `work` implies `agents`; adds work MCP, Pi extensions/models and Antex config.
  With `desktop-macos` this selects work bootstrap and the Arc login service.
- `homelab` adds Nightnode with `desktop-macos` and homelab MCP with `agents`.
  For example, `packages = ["desktop-macos", "homelab"]` adds only Nightnode
  to personal setup. `packages = ["desktop-macos", "work"]` omits homelab.

Deselecting packages does not undo past hook effects, stop running services or
remove generated data. To roll back, preview `dotter --dry-run undeploy` and
restore backups; review login items, installed packages and skills separately.

## Login services

Bootstrap leaves registered LaunchAgents running. It compares each plist to the
last version it registered (`~/.local/state/dotter/launchagents/`). A changed
or unknown version prompts a warning, not a restart. To explicitly unload and
reload **one** label (this interrupts that service), follow the printed command,
e.g. `python3 scripts/deploy-macos.py reload --profile personal --label org.alchemmist.hammerspoon`.
This does not run Homebrew or agent setup. For Arc use `--profile work` only
when no work relies on the mount. Nightnode has its own installer and restarts
its service on rebuild.

The `org.alchemmist.arcadia-mount` LaunchAgent mounts the registered `~/arcadia`
working copy after login, preserving its existing store and branch. It retries
failed starts every 30 seconds and leaves an already mounted working copy alone.
The mount runs in the foreground under launchd. Logs are in
`~/.local/state/arcadia-mount/`; credentials are loaded from the private shell
files. Extra Arc worktrees are mounted separately when needed. The pre-deploy
hook renders LaunchAgent paths for the current home directory and the post-deploy
hook creates their log directories before registration.

## Private data

Transfer `.private/` separately using secure storage. It is ignored by Git and
is not included in a clone. The migration snapshot preserves the original shell
files and `.config`, except runtime sockets and reproducible `node_modules`.
Symlinks are preserved as links, not copies of their targets.

For the full preset, restore the shell credentials before deploying:

```sh
mkdir -p "$HOME/.config/shell"
chmod 700 "$HOME/.config/shell"
install -m 600 .private/migration-2026-10-02/secrets.zsh "$HOME/.config/shell/secrets.zsh"
install -m 600 .private/migration-2026-10-02/secrets-after-customize.zsh "$HOME/.config/shell/secrets-after-customize.zsh"
```

Keep credentials, registry authentication, Graphite authentication, GitHub host
credentials, Podman machine connections, local databases, and generated state
private. Restore needed files from the snapshot or sign in again. The old Neovim
`lazy-lock.json` is retained privately; the Neovim submodule owns its current
configuration and package lock.

## Agent configuration

Antex and Codex TOML configuration, instruction files, hooks, and workflow scripts
are linked individually. Claude instructions, hooks, and commands are linked too.
The agent hook preflights every source and destination in `~/.agents/skills`
before installing links. Existing matching links are preserved; recorded links
(`~/.agents/.dotter-skills.json`) can follow a moved checkout. Back up and
resolve conflicts with other links or directories manually. The `arc-worktrees`
skill is installed only with `work`.

`macos/stefania-skills.txt` records the 47 migrated Stefania
and Graphify skills. `scripts/restore-stefania.py` uses the official Stefania
installers from `~/arcadia/zootopia/analytics/ml/stefania` to restore missing
skills, shared references, runtime modules, and the MCP client. Existing skill
copies and personal agent instructions are preserved. No corporate skill
contents or credentials are committed to this repository.

Each agent has a tracked `settings.public.json`. Secret environment values are
kept in `.private/agent-settings/<agent>/secrets.json`. The pre-deploy hook merges
these into `.private/agent-settings/<agent>/settings.json`; tracked templates
then deploy that JSON to `~/.<agent>/settings.json` without interpreting its
contents as another template. This also works on the first deployment, before
any generated files exist. The template cache is private and live settings have
mode `0600`. No secret values belong in the public file. On a fresh profile,
render creates an empty `secrets.json` and leaves authentication to the
environment or a new sign-in. If live settings or the private profile directory
already exist, restore a missing `secrets.json` from secure storage first.

After changing agent settings through an application, capture them before the
next deployment or commit:

```sh
python3 scripts/sync-agent-settings.py capture
```

Capture exports only approved public preferences. Other environment variables
stay in `.private/`. Unknown fields or edits to free-form sections such as hooks
stop capture before any file changes; review those sections manually before
updating the public file. If private keys would disappear, check the reported
names. Only for intentional removals, rerun with `--allow-secret-removal`.
Changed secrets are backed up alongside `secrets.json` as `secrets.json.bak.*`
with mode `0600`; keep backups private too.

Capture does not include authentication stores, session histories, SQLite
databases, approval-rule history, or plugin caches. Keep those in the existing
agent directories and migrate them separately if their history is needed.
The migration snapshot also retains the original agent configuration and skills.

KIT AISuite is installed under `~/.antex/aisuite/kit` and imported into the
global Antex configuration, hooks, rules, and skills. The KIT instructions apply
to KIT/yastore work in any Arcadia mount. Arc mounting does not create agent
configuration in the working copy. Update the home installation with:

```sh
~/.venvs/stefania/bin/python ~/scripts/ensure-kit-aisuite.py --refresh
```

The adapter generates into its home directory, isolates AISuite's Codex metadata,
preserves unrelated Antex settings, and rejects conflicting edits to managed
entries. AISuite's project auto-setup hook is omitted so it cannot recreate
project configuration. Run `make test-kit-aisuite` after changing the adapter.

## Machine-specific data

macOS app permissions and service accounts cannot be restored from Git. Some
agent and plugin paths assume the macOS username `antonmoss`; review them for a
different username. The iTerm2 AppSupport link points into
`~/Library/Application Support/iTerm2`; that data must be migrated separately.

Podman VM state, Syncthing device pairing, saved window positions, agent session
histories, private `~/.config/yastore/tvmtool.env`, and the corporate CA at
`~/.ssl/certs/YandexInternalRootCA.pem` are separate machine data.
The shell tolerates a missing Podman VM or TVM file during initial setup.
Package installation does not replace those data or request new credentials.

## Verify

```sh
make test-agent-settings
make test-kit-aisuite
make test-macos-deploy
python3 -B -m unittest discover -s tests -p test_dotter_profiles.py
# Full work restore only:
~/.venvs/stefania/bin/python scripts/restore-stefania.py --check
git diff --check
```

Confirm that `.private/`, shell credentials, and authentication files remain
ignored before staging. This preset preserves configuration; it does not back up
the full contents of `.antex`, `.codex`, or `.claude` to Git.

## Screensaver experiments

- [ASCII Eye](ascii-eye/README.md) — воспроизводимый WebGL → MP4 → нативная заставка macOS.
