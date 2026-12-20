.PHONY: test status diff apply verify
SUITE ?= all

test:
	@PYTHON="$(PYTHON)" ./scripts/test "$(SUITE)"

status:
	@chezmoi status

diff:
	@chezmoi diff

apply:
	@chezmoi apply

verify:
	@chezmoi verify
