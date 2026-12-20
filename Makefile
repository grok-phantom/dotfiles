.PHONY: test status diff apply verify
SUITE ?= all

test:
	@PYTHON="$(PYTHON)" ./scripts/test "$(SUITE)"

status:
	@./scripts/dotfiles status

diff:
	@./scripts/dotfiles diff

apply:
	@./scripts/dotfiles apply

verify:
	@./scripts/dotfiles verify
