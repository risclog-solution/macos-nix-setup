Setup development environment for Mac using Nix
===============================================

First install and update
------------------------

Just run this install script from your terminal:

```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/risclog-solution/macos-nix-setup/HEAD/install.sh)"
```

The installation consists of the following steps:

- Script starten: iTerm2, Developer Tools installieren
- Name und weitere Konfiguration eingeben, danach immer `y` auswählen
- Determinate Nix installieren
- Script wieder starten, bis Fehler `system activation must now be run as root` kommt
- Script wieder starten, sollte nun fehlerfrei durchlaufen
- Am Ende im iTerm noch `p10k configure` ausführen, damit die Schriftarten passen


Global changelog commit hook (Redmine #46937)
-------------------------------------------

Home Manager registers the changelog hook for `pre-commit` (migration) and
`prepare-commit-msg` (message prefilling), using Nix's Python 3.12 and an
immutable copy of the hook.
This requires Git with configuration-based hooks (tested with Git 2.56.1).
It also works in existing repositories without installing a local hook.
No `core.hooksPath` is set: conventional repository hooks (or hooks in an
already configured hooks directory) still run after configured hooks.

Staged additions to `CHANGES.rst` prefill commits opened without an explicit
message; `-m`, `-F`, merge, squash and amend messages remain unchanged.
`changelog.filename` is a literal path, not a command or pathspec.
The existing global `changelog.preprocess` value is unchanged for compatibility.
The updated hook recognizes that exact value without evaluating it, joins
nonempty lines and shortens Redmine issue links to `#123`. Unsetting it
preserves multiline normalization; other expressions are rejected.

The template symlink remains in place. Once its target has been updated,
running the same hook globally and locally does not duplicate the prefix.
Copies of the updated script are also idempotent. On the first commit in a
repository with a byte-identical executable copy of the previous version at
Git's effective `prepare-commit-msg` path, the global hook moves only that
file or symlink to a unique sibling backup named `prepare-commit-msg.legacy-*`.
The global hook then handles prefilling; existing backups and unrelated
hooks are untouched. If `pre-commit` is skipped (for example with
`--no-verify`), migration happens in
`prepare-commit-msg` instead: retry the commit after the backup, since Git
has already queued the old hook path by then.

A `core.hooksPath` outside the repository is not changed automatically. If
it contains the known old hook, move it manually before retrying. Other
legacy variants are not detected and may still duplicate the prefix or retain
their original Python evaluation and shell behavior. Inspect and move only
identified changelog copies; do not move unrelated or custom hooks.

To take over a reviewed worktree change, merge/apply it to `/opt/nixpkgs` first.
`install.sh` normally regenerates ignored personal `.nix` files from `.nix.in`
templates; `update_nix` downloads and runs that full installer. Merely switching
Home Manager after updating the tracked template leaves an old generated
`home-manager/modules/git.nix` unchanged.

For a targeted activation, manually transfer the `hook.risclog-changelog`
settings from `home-manager/modules/git.nix.in` into
the existing personal `home-manager/modules/git.nix`, preserving user name,
email and other personal settings. Alternatively regenerate that file from
the template and substitute `USERFULLNAME`/`USEREMAIL` as `install.sh` does.
Then review/build the existing personal flake and, when authorized, activate:

```
nix run github:nix-community/home-manager -- build --flake path:/opt/nixpkgs/#rlmbp2025
nix run github:nix-community/home-manager -- switch --flake path:/opt/nixpkgs/#rlmbp2025
```

Do not run `install.sh` or `update_nix` just to activate this targeted change.
No `git init` is needed in existing repositories.
Before takeover, retain the previous personal `git.nix` for rollback; restoring
it and switching Home Manager removes the global registration. The updated
local template script remains safe to use on its own. If a backed-up local
hook is needed again, inspect and restore it only after removing the global
registration and only if its original path is still free.

Isolated regression tests (no activation or personal Git config changes):

```
python3.12 -m unittest discover -s tests -v
```


Restore from Time Machine backup
--------------------------------

When you restore you MacOS from a backup, the Nix Setup is broken because not
everything is backed up. You then should first uninstall everything that was
left over with this guide:

https://nixos.org/manual/nix/unstable/installation/uninstall.html#macos

```
rm /Users/<USER>/.local/state/nix/profiles/home-manager*
rm /Users/<USER>/.local/state/home-manager/gcroots/current-home
```

Then, after a reboot, you can install everything from scatch.


Problems with Nix Users after Update to MacOS 15 Sequoia
--------------------------------------------------------

If you get errors after updating to MacOS 15 Sequoia like `error: the user '_nixbld1' in the group 'nixbld' does not exist`, you can fix this by running the following commands:

```
curl --proto '=https' --tlsv1.2 -sSf -L https://github.com/NixOS/nix/raw/master/scripts/sequoia-nixbld-user-migration.sh | bash -
```
