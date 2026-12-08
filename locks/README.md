# External provenance

Pinned on 2026-10-03. The source repository baseline was `7a618ee5c11894cb6739bb34c85d836b802cdb82`.

- Archive commits were resolved from each upstream's public Git refs, then the exact
  `https://codeload.github.com/OWNER/REPO/tar.gz/COMMIT` bytes were downloaded and SHA-256 hashed.
- Powerlevel10k retains the previous v1.18.0 selection, resolved to its commit.
- Jedi/Parso use the gitlink commits in the selected jedi-vim tree, rather than independent latest refs.
- Fonts use a fixed powerlevel10k-media commit and hashes of each raw TTF download.
- The Yazi smart-enter directory is selected from a fixed yazi-rs/plugins archive.
- Miniforge 26.9.4-2 (updated 2026-12-07; first pinned at 26.1.1-3) is a versioned release with all four existing OS/architecture choices.
  Its SHA-256 values were read from the matching official `.sh.sha256` release assets.
  The production installers were not executed during this review.

To review one archive update, resolve the intended ref with `git ls-remote`, download
the commit URL to a temporary file using HTTPS, then run `shasum -a 256 FILE`.
Review the upstream diff and change the matching revision, URL, and SHA-256 together.
For Miniforge, also review the release's OS requirements and compare a downloaded
installer against the upstream checksum before changing the lock. Never accept a
hash from a moving `latest` URL as a permanent lock.

Checksums bind reviewed bytes; they do not establish that all upstream code is safe.
Homebrew/apt package names are intentionally not described as reproducible version locks.

Gruvbox was added on 2026-10-08 at upstream commit
`ef8864bb42bf244f0295d1c5a403b27e3d139695`, using the same fixed-URL download and
SHA-256 procedure. It is managed separately at `.vim/bundle/gruvbox` so the Vim
theme does not depend on plugins bundled by the upstream Vim configuration.

Jedi's recursive dependencies were completed on 2026-10-08 for Python 3.14
compatibility. The existing Jedi and Parso locks resolve to the v0.20.0 and
v0.8.7 release commits, respectively; Jedi 0.20.0 requires Python 3.10+ and
Parso >=0.8.6,<0.9.0. No change to those pins or the jedi-vim pin was needed.
The two added archives use the gitlinks in the selected Jedi tree:

- typeshed: `4bb9d8351d0795fbc7dee3da069013a48641689d`
- django-stubs: `fd057010f6cbf176f57d1099e82be46d39b99cb9`

GitHub source archives omit nested submodule contents. Both stub directories
must therefore be locked and applied separately; otherwise an exact apply
removes the stubs required for completion. The fixed commit archives were
downloaded and SHA-256 hashed using the procedure above.

The ALE entry extracts `sources_non_forked/ale` from the same reviewed amix
archive and checksum as `.vim_runtime`. Its explicit target is `.vim/bundle/ale`
because `.vim_runtime/sources_non_forked` remains locally managed and ignored.
This adds no upstream version change and does not take over the local directory.

`verify` only reads installed state. The reviewed Quicklook patch revision and hash
live in `scripts/dotfiles_lib/quicklook.py` and must be reviewed with a lock update.
The lock pins source commits, not every upstream downloaded binary or build dependency.

The Yazi md-glow previewer was added on 2026-12-01 at yunmango/yazi-markdown-viewer
commit `74e48fc95fb1b8c704582b43ddbe7fb304dd0524` (main), using the same fixed-URL
download and SHA-256 procedure. Only `md-glow.yazi/` is extracted, as a chezmoi
external instead of `ya pkg`, so `package.toml` is not managed. It runs `glow`, which
the Homebrew lists already install; without it the plugin falls back to code preview.

Updated on 2026-12-07 with the same fixed-URL download and SHA-256 procedure:

- Oh My Zsh, fzf.vim and vim-oscyank move to their default-branch heads (no release tags).
- Powerlevel10k moves from v1.18.0 to the v1.21.0 release commit.
- jedi-vim moves to its head, whose Jedi gitlink is the v0.20.1 release commit; Parso
  (v0.8.7, required `>=0.8.7,<0.9.0`), typeshed and django-stubs gitlinks are unchanged.
- zsh-vi-mode stays put: its untagged master took about 80 refactoring commits in the
  week before review, so it waits for a release or a quieter head.
- yazi-rs/plugins stays put: `smart-enter.yazi`, the only extracted directory, is unchanged.
- Miniforge 26.9.4-2 installers were downloaded and matched the official `.sh.sha256` assets.
