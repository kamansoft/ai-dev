# aidev-workbench — the ONE shared image for every tool the agent skills run (probe calls, reports,
# crapper / dryer / mutator, uml-viewer, diagram rendering).
# Kept minimal on purpose: anything heavy (Python builds, the quality tools, Java, Clojure) is installed
# on demand into the shared volume /opt/ub by wb-init / wb-init-uml, and application containers mount that
# volume read-only (docs/architecture.md, "The workbench").
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.12
FROM ${UV_IMAGE} AS uv
FROM alpine:3.24
RUN apk add --no-cache bash ca-certificates curl jq python3 git \
 && git config --system --add safe.directory '*'
COPY --from=uv /uv /usr/local/bin/uv
COPY bin/wb-init bin/wb-init-uml /usr/local/bin/
ENV UB_HOME=/opt/ub UV_PYTHON_INSTALL_DIR=/opt/ub/python UV_CACHE_DIR=/tmp/uv-cache
WORKDIR /work
