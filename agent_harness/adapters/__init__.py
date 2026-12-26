"""Adapter registry."""
from agent_harness.adapters.base import ProjectAdapter
from agent_harness.adapters.local import LocalAdapter, sha256_file

DEFAULT_ADAPTER = LocalAdapter()

__all__ = ["DEFAULT_ADAPTER", "LocalAdapter", "ProjectAdapter", "sha256_file"]
