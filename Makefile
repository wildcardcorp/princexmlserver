CONTAINER_ENGINE ?= podman
IMAGE ?= localhost/princexmlserver:dev
TEST_IMAGE ?= localhost/princexmlserver:tests

.PHONY: help
help:
	@echo "Targets: lock build test start stop"

.PHONY: lock
lock:
	uv lock --upgrade

.PHONY: build
build:
	$(CONTAINER_ENGINE) build --platform=linux/amd64 -f Containerfile --target production -t $(IMAGE) .

.PHONY: test
test:
	$(CONTAINER_ENGINE) build --platform=linux/amd64 -f Containerfile --target test -t $(TEST_IMAGE) .
	$(CONTAINER_ENGINE) run --rm --platform=linux/amd64 $(TEST_IMAGE)

.PHONY: start
start: build
	$(CONTAINER_ENGINE) run -d --rm --platform=linux/amd64 --name=princexmlserver -p 6543:6543 $(IMAGE)

.PHONY: stop
stop:
	$(CONTAINER_ENGINE) stop princexmlserver
