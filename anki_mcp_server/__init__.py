# Vendor imports - must be first, before any other imports
import sys
from pathlib import Path

__version__ = "0.1.0"

# Packages we vendor that might conflict with other addons
_VENDOR_PACKAGES = ['mcp', 'pydantic', 'pydantic_core', 'starlette', 'uvicorn', 'anyio', 'httpx', 'websockets']


def _check_vendor_conflicts() -> list[str]:
    """Check if any vendored packages are already loaded (potential conflicts)."""
    conflicts = []
    for pkg in _VENDOR_PACKAGES:
        if pkg in sys.modules:
            conflicts.append(pkg)
    return conflicts


def _setup_vendor_path() -> None:
    """Add shared vendor directory to sys.path."""
    vendor_dir = Path(__file__).parent / "vendor"

    if not vendor_dir.exists():
        print("AnkiMCP Server Warning: vendor directory not found. Dependencies may be missing.")
        return

    # Check for conflicts before adding to path
    conflicts = _check_vendor_conflicts()
    if conflicts:
        print(
            f"AnkiMCP Server Warning: Packages {conflicts} already loaded by another addon. "
            "This may cause compatibility issues. If you experience problems, "
            "try disabling other addons that might use these packages."
        )

    shared_vendor = vendor_dir / "shared"

    # Add shared vendor to path (pure Python packages)
    if shared_vendor.exists():
        sys.path.insert(0, str(shared_vendor))
        print("AnkiMCP Server: Loaded shared vendor packages")
    else:
        print("AnkiMCP Server Warning: shared vendor directory not found")


# Setup shared vendor path first
_setup_vendor_path()

# Now lazy-load pydantic_core binary before any imports that use pydantic
from .dependency_loader import ensure_pydantic_core

if not ensure_pydantic_core():
    print("AnkiMCP Server Error: Failed to load pydantic_core. Addon will not function.")
    # Don't load the rest of the addon
    raise ImportError("AnkiMCP Server: pydantic_core not available")

"""
AnkiMCP Server - Model Context Protocol server addon for Anki.

This addon exposes Anki's collection to AI assistants via MCP.
"""

from typing import Optional

from aqt import gui_hooks, mw
from aqt.qt import QAction
from aqt.utils import showInfo

from .config import Config, ConfigManager
from .connection_manager import ConnectionManager

# Global instances
_config_manager: Optional[ConfigManager] = None
_connection_manager: Optional[ConnectionManager] = None


def _on_profile_opened() -> None:
    """Called when Anki profile is loaded - initialize and optionally connect."""
    global _config_manager, _connection_manager

    # Get addon package name for config manager
    # In __init__.py, __name__ is the package name directly (e.g., "ankimcp")
    addon_package = __name__

    _config_manager = ConfigManager(addon_package)
    config = _config_manager.load()

    _connection_manager = ConnectionManager(config)

    from .tools.clj import install as install_card_runtime

    try:
        install_card_runtime()
    except Exception as e:
        print(f"AnkiMCP Server: card runtime not installed: {e}")

    # Auto-connect if enabled
    if config.auto_connect_on_startup:
        valid, error = config.is_valid_for_mode()
        if valid:
            _connection_manager.start()
            print(f"AnkiMCP Server: Started in {config.mode} mode")
        else:
            # Log warning but don't crash
            print(f"AnkiMCP Server: Auto-connect skipped - {error}")


def _on_profile_will_close() -> None:
    """Called when profile is closing - stop connection and cleanup."""
    global _connection_manager, _config_manager
    if _connection_manager:
        _connection_manager.stop()
        _connection_manager = None
    _config_manager = None
    print("AnkiMCP Server: Stopped connection")


AUTO_SNAPSHOT_KEEP = 20


def _on_backup_did_complete() -> None:
    """Piggyback a CoW snapshot on Anki's own backup cadence.

    Anki's periodic backup already picks the moment when the collection is in a
    consistent state, so there is no separate timer to own here.
    """
    try:
        from .tools.history import journal_commit, snapshot_create, snapshot_prune
        result = snapshot_create(label="autobackup")
        # Snapshots are free at creation but pin the extents they reference, so an
        # unpruned series grows without bound as the live collection diverges.
        pruned = snapshot_prune(keep=AUTO_SNAPSHOT_KEEP, keep_speculative=3, confirm=True)
        # The journal is the part no other layer covers; archive it on the same beat.
        try:
            journal_commit()
        except Exception as e:
            print(f"AnkiMCP Server: journal commit skipped - {e}")
        print(f"AnkiMCP Server: snapshot {result.get('snapshot')} "
              f"({result.get('duration_ms')} ms), pruned {len(pruned.get('deleted', []))}")
    except Exception as e:
        # A failed snapshot must never interfere with Anki's backup.
        print(f"AnkiMCP Server: auto-snapshot skipped - {e}")


def _on_app_shutdown() -> None:
    """Called when Anki is shutting down - final cleanup."""
    global _connection_manager, _config_manager
    if _connection_manager:
        _connection_manager.stop()
        _connection_manager = None
    _config_manager = None


def _setup_menu() -> None:
    """Add AnkiMCP Server to Tools menu."""
    action = QAction("AnkiMCP Server Settings...", mw)
    action.triggered.connect(_show_settings)
    mw.form.menuTools.addAction(action)
    view = QAction("View cards in browser", mw)
    view.triggered.connect(_open_view)
    mw.form.menuTools.addAction(view)


def _open_view() -> None:
    from aqt.utils import openLink

    if _config_manager is None:
        showInfo("AnkiMCP Server: Not initialized. Please load a profile first.")
        return
    openLink(f"http://127.0.0.1:{_config_manager.load().http_port}/view/")


def _show_settings() -> None:
    """Show settings dialog."""
    # TODO: Implement full settings dialog in ui/config_dialog.py
    # For now, just show current status
    if _connection_manager is None or _config_manager is None:
        showInfo("AnkiMCP Server: Not initialized. Please load a profile first.")
        return

    status = (
        "connected" if _connection_manager.is_running else "disconnected"
    )
    config = _config_manager.load()

    info_parts = [
        f"Status: {status}",
        f"Server: http://{config.http_host}:{config.http_port}/",
        f"Auto-connect: {config.auto_connect_on_startup}",
        "",
        "Website: https://ankimcp.ai",
        "Created by Anatoly Tarnavsky",
    ]

    showInfo(f"AnkiMCP Server v{__version__}\n\n" + "\n".join(info_parts))


# Register lifecycle hooks
gui_hooks.profile_did_open.append(_on_profile_opened)
gui_hooks.profile_will_close.append(_on_profile_will_close)
gui_hooks.backup_did_complete.append(_on_backup_did_complete)

# App shutdown hook - ensures cleanup even if profile close doesn't fire
# (e.g., if user force quits or Anki crashes)
try:
    # This hook was added in Anki 2.1.50
    gui_hooks.app_will_close.append(_on_app_shutdown)
except AttributeError:
    # Fallback for older Anki versions - use profile close as best effort
    print(
        "AnkiMCP Server: Warning - app_will_close hook not available, using profile_will_close"
    )

# Setup menu when main window is ready
gui_hooks.main_window_did_init.append(_setup_menu)
