#!/usr/bin/env python3
"""Create symlinks from a dotfiles repository into ~/.config.

Behavior:
- Uses --dotfiles-path if provided.
- Otherwise tries ~/dotfiles.
- If ~/dotfiles is missing, asks the user for a path.
- Symlinks selected top-level entries into ~/.config.
- Creates backups of existing files/directories before replacement.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import sys
from pathlib import Path

DEFAULT_DOTFILES_PATH = Path("~/dotfiles").expanduser()
CONFIG_DIR = Path("~/.config").expanduser()

# Entries that are never deployed into ~/.config from the repository root.
IGNORE_NAMES = {
    ".git",
    ".gitignore",
    ".gitmodules",
    ".DS_Store",
    ".dotbot",
    ".stowrc",
    "README.md",
    "install.py",
    "install.conf.yaml",
    "setup.sh",
    "old-obsidian-hotkeys",
    "~",
}

# Optional top-level files that should be linked into ~/.config/<file>.
ALLOWED_TOP_LEVEL_FILES = {
    "starship.toml",
    "before_ai.nu",
    "copilot-completion.lua",
    "lazy-lock.json",
}


class Colors:
    INFO = "\033[38;2;166;227;161m"
    WARN = "\033[38;2;249;226;175m"
    ERROR = "\033[38;2;243;139;168m"
    RESET = "\033[0m"


def log_info(message: str) -> None:
    print(f"{Colors.INFO}[INFO]{Colors.RESET} {message}")


def log_warn(message: str) -> None:
    print(f"{Colors.WARN}[WARN]{Colors.RESET} {message}")


def log_error(message: str) -> None:
    print(f"{Colors.ERROR}[ERROR]{Colors.RESET} {message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Link dotfiles from a repository into ~/.config"
    )
    parser.add_argument(
        "--dotfiles-path",
        type=Path,
        default=None,
        help="Path to dotfiles repository (default: ~/dotfiles)",
    )
    parser.add_argument(
        "--config-path",
        type=Path,
        default=CONFIG_DIR,
        help="Target config directory (default: ~/.config)",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=None,
        help="Backup directory (default: ~/.config/.backup-dotfiles-<timestamp>)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show actions without making changes",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace existing files/directories by backing them up",
    )
    return parser.parse_args()


def resolve_dotfiles_path(path_arg: Path | None) -> Path:
    if path_arg is not None:
        candidate = path_arg.expanduser().resolve()
        if candidate.exists() and candidate.is_dir():
            return candidate
        raise FileNotFoundError(f"Dotfiles path does not exist: {candidate}")

    if DEFAULT_DOTFILES_PATH.exists() and DEFAULT_DOTFILES_PATH.is_dir():
        return DEFAULT_DOTFILES_PATH.resolve()

    user_input = input("Не найден ~/dotfiles. Введите путь к dotfiles: ").strip()
    if not user_input:
        raise FileNotFoundError("Путь к dotfiles не указан.")

    candidate = Path(user_input).expanduser().resolve()
    if not candidate.exists() or not candidate.is_dir():
        raise FileNotFoundError(f"Dotfiles path does not exist: {candidate}")
    return candidate


def ensure_dir(path: Path, dry_run: bool) -> None:
    if dry_run:
        return
    path.mkdir(parents=True, exist_ok=True)


def should_link(entry: Path) -> bool:
    name = entry.name

    if name in IGNORE_NAMES:
        return False

    if name.startswith("."):
        return False

    if entry.is_dir():
        return True

    if entry.is_file() and name in ALLOWED_TOP_LEVEL_FILES:
        return True

    return False


def is_same_symlink(destination: Path, source: Path) -> bool:
    if not destination.is_symlink():
        return False
    try:
        target = destination.resolve(strict=False)
        return target == source.resolve()
    except OSError:
        return False


def backup_existing(destination: Path, backup_dir: Path, dry_run: bool) -> None:
    relative_name = destination.name
    backup_path = backup_dir / relative_name

    if dry_run:
        log_info(f"[dry-run] backup: {destination} -> {backup_path}")
        return

    ensure_dir(backup_dir, dry_run=False)

    # Handle name collisions in backup directory.
    if backup_path.exists() or backup_path.is_symlink():
        suffix = dt.datetime.now().strftime("%H%M%S")
        backup_path = backup_dir / f"{relative_name}.{suffix}"

    shutil.move(str(destination), str(backup_path))
    log_info(f"Backup created: {backup_path}")


def create_symlink(source: Path, destination: Path, dry_run: bool) -> None:
    if dry_run:
        log_info(f"[dry-run] link: {destination} -> {source}")
        return

    os.symlink(source, destination)
    log_info(f"Linked: {destination} -> {source}")


def link_dotfiles(
    dotfiles_dir: Path,
    config_dir: Path,
    backup_dir: Path,
    force: bool,
    dry_run: bool,
) -> int:
    ensure_dir(config_dir, dry_run)

    entries = sorted(dotfiles_dir.iterdir(), key=lambda p: p.name.lower())
    candidates = [entry for entry in entries if should_link(entry)]

    if not candidates:
        log_warn("Нет подходящих файлов/папок для линковки в ~/.config")
        return 0

    linked_count = 0

    for source in candidates:
        destination = config_dir / source.name

        if destination.exists() or destination.is_symlink():
            if is_same_symlink(destination, source):
                log_info(f"Skip (already linked): {destination}")
                continue

            if not force:
                log_warn(
                    f"Skip (exists, use --force): {destination}"
                )
                continue

            backup_existing(destination, backup_dir, dry_run)

        create_symlink(source, destination, dry_run)
        linked_count += 1

    return linked_count


def main() -> int:
    args = parse_args()

    try:
        dotfiles_dir = resolve_dotfiles_path(args.dotfiles_path)
    except FileNotFoundError as error:
        log_error(str(error))
        return 1

    config_dir = args.config_path.expanduser().resolve()

    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    default_backup_dir = config_dir / f".backup-dotfiles-{timestamp}"
    backup_dir = (
        args.backup_dir.expanduser().resolve()
        if args.backup_dir is not None
        else default_backup_dir
    )

    log_info(f"Dotfiles path: {dotfiles_dir}")
    log_info(f"Config path:   {config_dir}")
    if args.dry_run:
        log_info("Dry run mode enabled")

    linked_count = link_dotfiles(
        dotfiles_dir=dotfiles_dir,
        config_dir=config_dir,
        backup_dir=backup_dir,
        force=args.force,
        dry_run=args.dry_run,
    )

    log_info(f"Done. Created links: {linked_count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
