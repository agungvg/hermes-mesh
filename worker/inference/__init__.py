"""Hermes Mesh inference backends."""

from . import ollama_backend, stub_backend

BACKENDS = {
    "stub": stub_backend,
    "ollama": ollama_backend,
}


def get_backend(name: str):
    try:
        return BACKENDS[name]
    except KeyError:
        raise ValueError(
            f"unknown backend {name!r}; choose one of {sorted(BACKENDS)}"
        )
