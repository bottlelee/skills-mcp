# Skills MCP server — delivery / CI gate + convenience targets.
#
# `make test` is the container-first test gate (Constitution Principle I): it
# builds the image and runs the full suite inside it. All-green is the delivery
# / CI verdict; a host-side pytest run does not count.

IMAGE ?= mcp-skills
CONTAINER ?= skills-mcp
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
# target's port mapping alone no longer reaches host clients — set MCP_SKILLS_HTTP_HOST=0.0.0.0 in
# the environment when invoking `make run` to re-expose a center deployment; bare `-e NAME` lines
# below pass TOKEN / HOST / ALLOW_NO_AUTH through from the host env (unset = not added). The
# image also fails closed without MCP_SKILLS_HTTP_TOKEN unless MCP_SKILLS_ALLOW_NO_AUTH=1 (local
# trusted-network deployments only). In-container HEALTHCHECK polls 127.0.0.1 — unaffected.
#
# `--replace` makes this idempotent: re-running upgrades in place (old container removed first,
# named volume keeps the data). The container is persistent (--restart=always, no --rm): it comes
# back after crashes/engine restarts; boot-time auto-start needs podman-restart.service / linger on
# rootless hosts (`systemctl --user enable --now podman-restart.service`, or `loginctl
# enable-linger $USER` for system-level).
run:
	podman run --replace -d --name $(CONTAINER) --restart=always \
	    -p $(PORT):$(PORT) \
	    -v $(DATA_VOLUME):/data \
	    -e MCP_SKILLS_HTTP_TOKEN \
	    -e MCP_SKILLS_HTTP_HOST \
	    -e MCP_SKILLS_ALLOW_NO_AUTH \
	    $(IMAGE)

# Drop into a shell in the image.
shell:
	podman run --rm --entrypoint /bin/bash $(IMAGE)

# Health-check the running container.
healthcheck:
	podman exec $(CONTAINER) curl -fsS http://127.0.0.1:$(PORT)/health || echo UNHEALTHY

# Remove the container and image.
clean:
	podman rm -f $(CONTAINER) 2>/dev/null || true
	podman rmi $(IMAGE) 2>/dev/null || true
