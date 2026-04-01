#!/usr/bin/env python3
"""Style-OS helper: source selection, app selection, theme apply, and linking.

Features:
- dotfiles path from --dotfiles-path, or ~/dotfiles, or prompt.
- choose workflow:
  1) link directly from original dotfiles
  2) create copy, apply theme to selected apps, then link from copy
- choose apps from discovered entries (no manual typing required)
- safe replacement with backups when --force is used
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Callable

DEFAULT_DOTFILES_PATH = Path("~/dotfiles").expanduser()
DEFAULT_CONFIG_DIR = Path("~/.config").expanduser()
DEFAULT_WORK_DIR = Path("~/.style-os/workspaces").expanduser()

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


ThemeApplier = Callable[[Path], bool]


def log_info(message: str) -> None:
    print(f"{Colors.INFO}[INFO]{Colors.RESET} {message}")


def log_warn(message: str) -> None:
    print(f"{Colors.WARN}[WARN]{Colors.RESET} {message}")


def log_error(message: str) -> None:
    print(f"{Colors.ERROR}[ERROR]{Colors.RESET} {message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Style-OS dotfiles workflow")
    parser.add_argument("--dotfiles-path", type=Path, default=None)
    parser.add_argument("--config-path", type=Path, default=DEFAULT_CONFIG_DIR)
    parser.add_argument("--backup-dir", type=Path, default=None)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK_DIR)
    parser.add_argument("--source-mode", choices=["original", "copy"], default=None)
    parser.add_argument("--apps", default=None, help="Comma-separated app names (e.g. nvim,ghostty)")
    parser.add_argument("--theme", choices=["catppuccin-mocha", "tokyonight"], default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def ensure_dir(path: Path, dry_run: bool) -> None:
    if not dry_run:
        path.mkdir(parents=True, exist_ok=True)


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


def should_link(entry: Path) -> bool:
    name = entry.name
    if name in IGNORE_NAMES or name.startswith("."):
        return False
    return entry.is_dir() or (entry.is_file() and name in ALLOWED_TOP_LEVEL_FILES)


def discover_apps(dotfiles_dir: Path) -> list[Path]:
    entries = sorted(dotfiles_dir.iterdir(), key=lambda p: p.name.lower())
    return [entry for entry in entries if should_link(entry)]


def select_source_mode(source_mode_arg: str | None) -> str:
    if source_mode_arg in {"original", "copy"}:
        return source_mode_arg

    print("\nВыбери режим переноса:")
    print("  [1] Из оригинальных dotfiles -> ~/.config")
    print("  [2] Из копии (с применением темы) -> ~/.config")
    while True:
        selected = input("Выбор (1/2): ").strip()
        if selected == "1":
            return "original"
        if selected == "2":
            return "copy"
        log_warn("Нужно выбрать 1 или 2")


def parse_apps_argument(apps_arg: str, available_apps: list[Path]) -> list[Path]:
    by_name = {p.name.lower(): p for p in available_apps}
    result: list[Path] = []
    for raw in apps_arg.split(","):
        name = raw.strip().lower()
        if not name:
            continue
        if name not in by_name:
            raise ValueError(f"Unknown app: {raw.strip()}")
        result.append(by_name[name])
    if not result:
        raise ValueError("No apps selected")
    return result


def select_apps(available_apps: list[Path], apps_arg: str | None) -> list[Path]:
    if not available_apps:
        raise RuntimeError("Нет доступных приложений в dotfiles")

    if apps_arg is not None:
        return parse_apps_argument(apps_arg, available_apps)

    print("\nДоступные приложения для переноса:")
    for i, app in enumerate(available_apps, start=1):
        print(f"  [{i}] {app.name}")
    print("  [a] Выбрать все")

    while True:
        raw = input("Выбери по номерам (например: 1,3,8) или a: ").strip().lower()
        if raw == "a":
            return available_apps

        parts = [x.strip() for x in raw.split(",") if x.strip()]
        if not parts:
            log_warn("Нужно выбрать хотя бы один пункт")
            continue

        try:
            indexes = sorted({int(x) for x in parts})
        except ValueError:
            log_warn("Используй номера через запятую")
            continue

        if any(i < 1 or i > len(available_apps) for i in indexes):
            log_warn("Есть номер вне диапазона")
            continue

        return [available_apps[i - 1] for i in indexes]


def select_theme(theme_arg: str | None) -> str:
    if theme_arg in {"catppuccin-mocha", "tokyonight"}:
        return theme_arg

    print("\nВыбери тему для копии dotfiles:")
    print("  [1] catppuccin-mocha")
    print("  [2] tokyonight")
    while True:
        selected = input("Выбор (1/2): ").strip()
        if selected == "1":
            return "catppuccin-mocha"
        if selected == "2":
            return "tokyonight"
        log_warn("Нужно выбрать 1 или 2")


def replace_file_regex(file_path: Path, pattern: str, replacement: str) -> bool:
    if not file_path.exists() or not file_path.is_file():
        return False

    original = file_path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, original, flags=re.MULTILINE)
    if count == 0 or updated == original:
        return False

    file_path.write_text(updated, encoding="utf-8")
    return True


def apply_theme_ghostty(dotfiles_copy: Path, theme: str) -> bool:
    ghostty_config = dotfiles_copy / "ghostty" / "config"
    if theme == "catppuccin-mocha":
        value = "theme = Catppuccin Mocha"
    else:
        value = "theme = TokyoNight"
    return replace_file_regex(ghostty_config, r"^\s*theme\s*=\s*.*$", value)


def apply_theme_nvim(dotfiles_copy: Path, theme: str) -> bool:
    settings_file = dotfiles_copy / "nvim" / "lua" / "plugins" / "settings.lua"
    lazy_file = dotfiles_copy / "nvim" / "lua" / "config" / "lazy.lua"

    changed_any = False
    if theme == "catppuccin-mocha":
        changed_any |= replace_file_regex(
            settings_file,
            r'require\("catppuccin"\)\.load\(\)|vim\.cmd\.colorscheme\("tokyonight-night"\)',
            'require("catppuccin").load()',
        )
        changed_any |= replace_file_regex(
            lazy_file,
            r'install\s*=\s*\{\s*colorscheme\s*=\s*\{\s*"[^"]+"\s*\}\s*\}',
            'install = { colorscheme = { "catppuccin" } }',
        )
    else:
        changed_any |= replace_file_regex(
            settings_file,
            r'require\("catppuccin"\)\.load\(\)|vim\.cmd\.colorscheme\("tokyonight-night"\)',
            'vim.cmd.colorscheme("tokyonight-night")',
        )
        changed_any |= replace_file_regex(
            lazy_file,
            r'install\s*=\s*\{\s*colorscheme\s*=\s*\{\s*"[^"]+"\s*\}\s*\}',
            'install = { colorscheme = { "tokyonight" } }',
        )

    return changed_any


def apply_theme_to_copy(dotfiles_copy: Path, selected_apps: list[Path], theme: str) -> None:
    handlers: dict[str, ThemeApplier] = {
        "ghostty": lambda p: apply_theme_ghostty(p, theme),
        "nvim": lambda p: apply_theme_nvim(p, theme),
    }

    for app in selected_apps:
        handler = handlers.get(app.name)
        if handler is None:
            log_warn(f"Для {app.name} пока нет автоматического применения темы")
            continue

        changed = handler(dotfiles_copy)
        if changed:
            log_info(f"Тема {theme} применена для {app.name}")
        else:
            log_warn(f"Не удалось изменить тему для {app.name} (файл не найден или шаблон не совпал)")


def create_copy(dotfiles_dir: Path, work_dir: Path, dry_run: bool) -> Path:
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    destination = work_dir / f"dotfiles-{timestamp}"
    if dry_run:
        log_info(f"[dry-run] copy: {dotfiles_dir} -> {destination}")
        return destination

    ensure_dir(work_dir, dry_run=False)
    shutil.copytree(dotfiles_dir, destination)
    log_info(f"Создана копия dotfiles: {destination}")
    return destination


def is_same_symlink(destination: Path, source: Path) -> bool:
    if not destination.is_symlink():
        return False
    try:
        return destination.resolve(strict=False) == source.resolve()
    except OSError:
        return False


def backup_existing(destination: Path, backup_dir: Path, dry_run: bool) -> None:
    backup_path = backup_dir / destination.name
    if dry_run:
        log_info(f"[dry-run] backup: {destination} -> {backup_path}")
        return

    ensure_dir(backup_dir, dry_run=False)
    if backup_path.exists() or backup_path.is_symlink():
        backup_path = backup_dir / f"{destination.name}.{dt.datetime.now().strftime('%H%M%S')}"

    shutil.move(str(destination), str(backup_path))
    log_info(f"Backup created: {backup_path}")


def create_symlink(source: Path, destination: Path, dry_run: bool) -> None:
    if dry_run:
        log_info(f"[dry-run] link: {destination} -> {source}")
        return
    os.symlink(source, destination)
    log_info(f"Linked: {destination} -> {source}")


def link_selected_apps(
    source_dotfiles_dir: Path,
    selected_app_names: set[str],
    config_dir: Path,
    backup_dir: Path,
    force: bool,
    dry_run: bool,
) -> int:
    ensure_dir(config_dir, dry_run)

    linked_count = 0
    for entry in discover_apps(source_dotfiles_dir):
        if entry.name not in selected_app_names:
            continue

        destination = config_dir / entry.name
        if destination.exists() or destination.is_symlink():
            if is_same_symlink(destination, entry):
                log_info(f"Skip (already linked): {destination}")
                continue
            if not force:
                log_warn(f"Skip (exists, use --force): {destination}")
                continue
            backup_existing(destination, backup_dir, dry_run)

        create_symlink(entry, destination, dry_run)
        linked_count += 1

    return linked_count


def main() -> int:
    args = parse_args()

    try:
        dotfiles_dir = resolve_dotfiles_path(args.dotfiles_path)
    except FileNotFoundError as error:
        log_error(str(error))
        return 1

    available_apps = discover_apps(dotfiles_dir)
    if not available_apps:
        log_error("В dotfiles не найдено ни одного приложения для линковки")
        return 1

    source_mode = select_source_mode(args.source_mode)
    selected_apps = select_apps(available_apps, args.apps)
    selected_app_names = {app.name for app in selected_apps}

    config_dir = args.config_path.expanduser().resolve()
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = (
        args.backup_dir.expanduser().resolve()
        if args.backup_dir is not None
        else config_dir / f".backup-dotfiles-{timestamp}"
    )

    source_dir_for_linking = dotfiles_dir
    if source_mode == "copy":
        theme = select_theme(args.theme)
        work_dir = args.work_dir.expanduser().resolve()
        source_dir_for_linking = create_copy(dotfiles_dir, work_dir, args.dry_run)

        if not args.dry_run:
            selected_paths_in_copy = [source_dir_for_linking / name for name in selected_app_names]
            apply_theme_to_copy(source_dir_for_linking, selected_paths_in_copy, theme)
        else:
            log_info(f"[dry-run] theme apply skipped (theme: {theme})")

    log_info(f"Dotfiles source: {source_dir_for_linking}")
    log_info(f"Config path:     {config_dir}")
    log_info(f"Apps selected:   {', '.join(sorted(selected_app_names))}")
    if args.dry_run:
        log_info("Dry run mode enabled")

    linked_count = link_selected_apps(
        source_dotfiles_dir=source_dir_for_linking,
        selected_app_names=selected_app_names,
        config_dir=config_dir,
        backup_dir=backup_dir,
        force=args.force,
        dry_run=args.dry_run,
    )

    log_info(f"Done. Created links: {linked_count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
