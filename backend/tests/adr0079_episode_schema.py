"""Isolated L2 fixture uses the same DDL as the application migration."""

from importlib import import_module

_migration = import_module("migrations.versions.20261202_1910_memory_episode")
upgrade = _migration.upgrade
downgrade = _migration.downgrade
