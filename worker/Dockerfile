# Hermes Mesh worker node — Nosana container.
#
# NOTE: this Dockerfile is provided for the Nosana deployment and could NOT
# be built on the build VM (no Docker daemon: dockerd fails there with
# "iptables ... Permission denied (you must be root)"). Build + test it on
# a host with a running Docker daemon, or let Nosana build it.
#
# The image carries: Foundry (forge) + Python 3 + the worker code.
# Inference backend is pluggable via env:
#   HERMES_MESH_BACKEND=ollama  OLLAMA_HOST=http://localhost:11434
#   HERMES_MESH_MODEL=llama3:8b
# An Ollama sidecar (or vLLM in Ollama-compat mode) must run alongside
# the worker on the Nosana node and serve the model.
FROM ghcr.io/foundry-rs/foundry:latest

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY worker/ ./worker/
COPY coordinator/ ./coordinator/
COPY proof/ ./proof/
COPY demo/ ./demo/
COPY coordinator/tasks.json ./coordinator/tasks.json

ENV HERMES_MESH_BACKEND=ollama
ENV OLLAMA_HOST=http://localhost:11434
ENV HERMES_MESH_MODEL=llama3:8b

# One task per container invocation; the coordinator re-queues on failure.
ENTRYPOINT ["python3", "worker/worker.py"]
CMD ["--node-id", "nosana-1", "--task", "tasks/demo-vault-001.json", \
     "--backend", "ollama", "--out", "results/nosana-1.json"]
