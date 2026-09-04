"""Authenticated remote FashionLab client surface."""

from fashionlab.remote.client import (
    RemoteFashionLabClient,
    RemoteFashionLabError,
    RemoteServerConfig,
)

__all__ = ["RemoteFashionLabClient", "RemoteFashionLabError", "RemoteServerConfig"]
