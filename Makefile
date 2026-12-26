# Skills MCP server — delivery / CI gate + convenience targets.
#
# `make test` is the container-first test gate (Constitution Principle I): it
# builds the image and runs the full suite inside it. All-green is the delivery
# / CI verdict; a host-side pytest run does not count.

IMAGE ?= mcp-skills
BASE_IMAGE ?= python:3.12-slim
PORT ?= 9527
DATA_VOLUME ?= skills-data

.PHONY: all test build run shell healthcheck clean

# Container-first test gate: build the image, run pytest inside it.
# ≙ podman build --format docker -t $(IMAGE) . && podman run --rm --entrypoint python3 $(IMAGE) -m pytest -q tests
test:
	podman build --format docker -t $(IMAGE) .
	podman run --rm --entrypoint python3 $(IMAGE) -m pytest -q tests

# Build the image (OCI/docker format so the HEALTHCHECK survives podman).
build:
	podman build --format docker --build-arg BASE_IMAGE=$(BASE_IMAGE) -t $(IMAGE) .

# Run the HTTP center server in the background, port-mapped $(PORT):$(PORT).
# FR-019 (003 hardening): the server binds LOOPBACK-ONLY by default (127.0.0.1 + ::1), so this
# target's port mapping alone no longer reaches host clients — re-exposing a center deployment
# requires an explicit MCP_SKILLS_HTTP_HOST override inside the container, which this target does
# not forward; run `podman run` directly with e.g. -e MCP_SKILLS_HTTP_HOST=0.0.0.0 (see README's
# FR-019 upgrade note). The in-container HEALTHCHECK polls 127.0.0.1 — unaffected by the default.
run:
	podman run --rm -d --name skills \
	    -p $(PORT):$(PORT) \
	    -v $(DATA_VOLUME):/data \
	    -e MCP_SKILLS_HTTP_TOKEN=$$(shell echo $$MCP_SKILLS_HTTP_TOKEN) \
	    $(IMAGE)

# Drop into a shell in the image.
shell:
	podman run --rm --entrypoint /bin/bash $(IMAGE)

# Health-check the running container.
healthcheck:
	podman exec skills curl -fsS http://127.0.0.1:$(PORT)/health || echo UNHEALTHY

# Remove the container and image.
clean:
	podman rm -f skills 2>/dev/null || true
	podman rmi $(IMAGE) 2>/dev/null || true
