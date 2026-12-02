# Every target delegates to scripts/tasks.sh, which holds the actual commands.
# Without make (for example on Windows), run the same tasks with: sh scripts/tasks.sh <task>

TASKS := setup up down logs migrate seed-admin schema test test-api test-web lint format

.PHONY: $(TASKS) revision

$(TASKS):
	@sh scripts/tasks.sh $@

# Usage: make revision m="add phone to users"
revision:
	@sh scripts/tasks.sh revision "$(m)"
