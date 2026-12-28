"""CTF Brain runtime — grounded CTF retrieval for agents.

Public API:
    from ctf_brain import get_brain
    b = get_brain(); b.brief("<challenge text>")
"""
from importlib.metadata import PackageNotFoundError, version

from .core import Brain, get_brain  # noqa: F401

try:
    __version__ = version("ctf-brain")
except PackageNotFoundError:      # running from a source tree that was never installed
    __version__ = "0+unknown"
