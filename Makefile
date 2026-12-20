.PHONY: test status diff apply verify
SUITE ?= all
REPORT_DIR ?=

test:
	@PYTHON="$(PYTHON)" ./scripts/test "$(SUITE)" $(if $(REPORT_DIR),--report-dir "$(REPORT_DIR)")

status:
	@./scripts/dotfiles status

diff:
	@./scripts/dotfiles diff

apply:
	@./scripts/dotfiles apply

verify:
	@./scripts/dotfiles verify
