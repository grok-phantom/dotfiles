# Local tests and CI

Run `./scripts/test all` (`make test` is an alias). Requires Python 3.11+, Git,
chezmoi, Bash and Zsh; `PYTHON=/path/to/python3.13` overrides interpreter lookup.

```sh
./scripts/test all
./scripts/test unit
./scripts/test static
./scripts/test cached-externals --cache /path/to/reviewed-upstream-cache
./scripts/test runtime --cache /path/to/reviewed-upstream-cache
```

| Suite | What it runs |
| --- | --- |
| `unit` | `unittest discover -s tests -v` in isolated temp `HOME`/XDG with real `chezmoi` and mocked network/package installers |
| `static` | Parses Python/JSON/TOML files, renders templated shell files (`darwin`/`linux` × `core`/`full`) before `zsh -n`/`bash -n`/`sh -n`, runs `git diff --check`, checks `external-lock.json` format |
| `cached-externals` | Verifies SHA-256 of 20 local cached locked resources and runs temporary `full` apply/verify/repeat |
| `runtime` | Same as `cached-externals`, plus Zsh/Vim/Tmux smoke checks in the synthetic `HOME` |

Exit status: `0` passed, `1` failed, `2` blocked (missing dependency or cache).
CI (`.github/workflows/tests.yml`) runs `./scripts/test all` on Ubuntu 24.04, Ubuntu 26.04
and macOS 26, plus `python -B scripts/check-linux --profile core --apt` on Ubuntu.
Secret scanning runs in [`.github/workflows/secrets.yml`](../.github/workflows/secrets.yml).
