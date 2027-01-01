# eliciter — show you again what you've been reading and writing, and ask what you say.
# Thin targets over scripts/; the scripts are the interface, this is the shortcut.

.DEFAULT_GOAL := help
SHELL := /bin/bash

.PHONY: help ui ui-up ui-down ui-status ui-restart doctor test sweep queue interests gather prompts tweets books import-tweets write clean

help:              ## show this help
	@grep -hE '^[a-z-]+:.*?##' $(MAKEFILE_LIST) \
	  | awk 'BEGIN{FS=":.*?## "}{printf "  \033[1;36m%-12s\033[0m %s\n", $$1, $$2}'

ui:                ## serve the UI in the foreground at http://127.0.0.1:8473 (Ctrl-C to stop)
	@bash scripts/ui.sh run

ui-up:             ## start the UI detached in the background (ARGS=--tailscale to serve the tailnet over HTTPS)
	@bash scripts/ui.sh start $(ARGS)

ui-down:           ## stop the background UI started with ui-up
	@bash scripts/ui.sh stop

ui-status:         ## check whether the background UI is running
	@bash scripts/ui.sh status

ui-restart:        ## restart the background UI the way it was started (or with ARGS=…)
	@bash scripts/ui.sh restart $(ARGS)

doctor:            ## check every source is readable, and read-only
	@bash scripts/doctor.sh

test:              ## run the tests (read-only gate + every UI route answers)
	@bash scripts/test.sh

sweep:             ## sweep arxiv into state/candidates.json (then ask a session to pick)
	@bash scripts/sweep.sh fetch

queue:             ## show what is waiting to be read
	@bash scripts/papers.sh

interests:         ## the interest profile (tune it in a session: the tune-interests skill)
	@bash scripts/interests.sh

gather:            ## read every source into state/material.json (the skill does this for you)
	@bash scripts/gather.sh

prompts:           ## validate + render the prompts a session wrote
	@bash scripts/prompts.sh render

tweets:            ## your finalized tweet drafts, and recent topics
	@bash scripts/tweets.sh show

books:             ## your reading list outside arxiv, newest read first
	@bash scripts/books.sh

import-tweets:     ## import an X archive into tweets/ (newest in tweets/archives/, or ARCHIVE=path)
	@bash scripts/import-tweets.sh $(if $(ARCHIVE),"$(ARCHIVE)")

write:             ## list prompts on offer (then: scripts/write.sh <n> <place>)
	@bash scripts/write.sh

clean:             ## remove generated prompts (keeps the queue)
	@rm -rf prompts/*.md && echo "[eliciter] cleaned (state/ kept)"
