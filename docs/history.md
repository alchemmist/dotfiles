# Decisions and historical evidence

These are retrospective records of implemented choices, not claims of formal approval. For current instructions use [deployment](deployment.md) and [sync](sync.md).

## Preserve owner restores while allowing partial adoption

**Current.** `0f2b83ef` split profiles; `d080a9eb` introduced optional packages, local layers and pre-pull review. Instead of requiring replacement of application startup files, [layered mappings](../.dotter/layered.toml) move upstream entries aside. This lets the user own import order. Existing owner names still imply personal settings. Changing a dependency can therefore widen both file ownership and hook execution. Protect positive and negative cases in [profile tests](../tests/test_dotter_profiles.py).

## Separate destination preview from live update review

**Current.** `15c85b3f` added [disposable preview](../tools/preview.py). A real checkout may already serve live files, so preview after a pull cannot protect the previous state. Keep [incoming-path review](../tools/dotfiles-updates.py) offline and separate. The tradeoff is that neither models the other’s state. See [three questions](deployment.md#three-different-questions).

## Change trails

| Evidence | What not to lose |
| --- | --- |
| [Audit](../AUDIT.md) against `a0f8ba13`, then `0f2b83ef` | Findings and subsequent fixes are historical. Recheck current tests before treating an item as open. |
| `da222924` and [gitlink](../.gitmodules) | Old `nvim/lua` history is not the current edit location. Investigate pinned Neovim separately. |
| `9035bcc2`, `f7a69750` | Pi extensions and themes became non-recursive directory links; the Cursor provider was disabled. A directory link can expose untracked local files even when Git-based preview cannot. See [Pi](clients.md). |
| `59efe92e`, `ed9539fa` | [Pi](../pi/README.md) detects real checkout roots and loads KIT rules from the mount. A linked rule snapshot does not imply runtime use. |
| `7001dcef`, `77005e33` | Duplicate book titles and stale generated pages were separate fixes. Preserve both when changing [publication](automation.md). |
| `290f4903` | Waybar shutdown tracks its own child; do not replace this with a global kill. [Ownership tests](../tests/test_linux_helpers.py) distinguish the two cases. |
| `2c12786c` | Single-pass PNG rendering and AppKit clipboard transfer supersede older screenshot paths. Follow [current pipeline](screenshots.md). |

These changes do not by themselves establish incident causes or frequency. Use `git log --follow -- path` and `git show HASH -- path` to check the relevant transition, not just a merge title.
