#!/usr/bin/env python3
"""Style-OS helper with GUI + CLI.

- Shows only apps with implemented style support.
- Supports only Catppuccin flavors for now.
- Can link from original dotfiles, or from a themed copy.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable

DEFAULT_DOTFILES_PATH = Path("~/dotfiles").expanduser()
DEFAULT_CONFIG_DIR = Path("~/.config").expanduser()
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_COPY_PATH = PROJECT_ROOT / "copied_dotfiles"
CATPPUCCIN_FLAVORS = ("latte", "frappe", "macchiato", "mocha")
CATPPUCCIN_ACCENTS = (
    "default",
    "rosewater",
    "flamingo",
    "pink",
    "mauve",
    "red",
    "maroon",
    "peach",
    "yellow",
    "green",
    "teal",
    "sky",
    "sapphire",
    "blue",
    "lavender",
)

# app name shown in UI/CLI -> source entry inside dotfiles root
APP_SOURCE_PATHS: dict[str, str] = {
    "ghostty": "ghostty",
    "nvim": "nvim",
    "sketchybar": "sketchybar",
    "nushell": "nushell",
    "television": "television",
    "yazi": "yazi",
    "zsh": "zshrc",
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
    parser = argparse.ArgumentParser(description="Style-OS dotfiles workflow")
    parser.add_argument(
        "--cli", action="store_true", help="Use terminal prompts instead of GUI"
    )
    parser.add_argument("--dotfiles-path", type=Path, default=None)
    parser.add_argument("--config-path", type=Path, default=DEFAULT_CONFIG_DIR)
    parser.add_argument("--backup-dir", type=Path, default=None)
    parser.add_argument("--copy-path", type=Path, default=DEFAULT_COPY_PATH)
    parser.add_argument("--source-mode", choices=["original", "copy"], default=None)
    parser.add_argument("--apps", default=None, help="Comma-separated app names")
    parser.add_argument(
        "--theme",
        choices=[f"catppuccin-{f}" for f in CATPPUCCIN_FLAVORS],
        default=None,
    )
    parser.add_argument("--accent", choices=CATPPUCCIN_ACCENTS, default=None)
    parser.add_argument(
        "--recreate-copy",
        action="store_true",
        help="Recreate copied_dotfiles from original",
    )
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


def replace_file_regex(file_path: Path, pattern: str, replacement: str) -> bool:
    if not file_path.exists() or not file_path.is_file():
        return False
    original = file_path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, original, flags=re.MULTILINE)
    if count == 0 or updated == original:
        return False
    file_path.write_text(updated, encoding="utf-8")
    return True


def catppuccin_title(flavor: str) -> str:
    return f"Catppuccin {flavor.capitalize()}"


def apply_theme_ghostty(dotfiles_copy: Path, flavor: str) -> bool:
    ghostty_config = dotfiles_copy / "ghostty" / "config"
    return replace_file_regex(
        ghostty_config,
        r"^\s*theme\s*=\s*.*$",
        f"theme = {catppuccin_title(flavor)}",
    )


def apply_theme_nvim(dotfiles_copy: Path, flavor: str, accent: str) -> bool:
    settings_file = dotfiles_copy / "nvim" / "lua" / "plugins" / "settings.lua"
    lazy_file = dotfiles_copy / "nvim" / "lua" / "config" / "lazy.lua"
    if not settings_file.exists() or not settings_file.is_file():
        return False

    original = settings_file.read_text(encoding="utf-8")
    updated = original

    replacement_block = (
        "colorscheme = function()\n"
        f'        vim.g.catppuccin_flavour = "{flavor}"\n'
        f'        vim.g.style_os_catppuccin_accent = "{accent}"\n'
        "\n"
        '        local ok_catppuccin, catppuccin = pcall(require, "catppuccin")\n'
        "        if not ok_catppuccin then\n"
        "          return\n"
        "        end\n"
        "\n"
        "        local selected_accent = vim.g.style_os_catppuccin_accent\n"
        '        if selected_accent and selected_accent ~= "default" then\n'
        '          local ok_palettes, palettes = pcall(require, "catppuccin.palettes")\n'
        "          if ok_palettes then\n"
        "            local palette = palettes.get_palette(vim.g.catppuccin_flavour)\n"
        "            if palette and palette[selected_accent] then\n"
        "              catppuccin.setup({\n"
        "                color_overrides = {\n"
        "                  [vim.g.catppuccin_flavour] = {\n"
        "                    mauve = palette[selected_accent],\n"
        "                  },\n"
        "                },\n"
        "              })\n"
        "            end\n"
        "          end\n"
        "        end\n"
        "\n"
        "        catppuccin.load()\n"
        "      end,"
    )

    updated = re.sub(
        r"colorscheme\s*=\s*function\(\)[\s\S]*?end,",
        replacement_block,
        updated,
        count=1,
    )

    changed_any = False
    if updated != original:
        settings_file.write_text(updated, encoding="utf-8")
        changed_any = True

    changed_any |= replace_file_regex(
        lazy_file,
        r'install\s*=\s*\{\s*colorscheme\s*=\s*\{\s*"[^"]+"\s*\}\s*\}',
        'install = { colorscheme = { "catppuccin" } }',
    )

    return changed_any


def apply_theme_sketchybar(dotfiles_copy: Path, flavor: str, accent: str) -> bool:
    del accent
    settings_file = dotfiles_copy / "sketchybar" / "settings.lua"
    return replace_file_regex(
        settings_file,
        r'^\s*THEME\s*=\s*"[^"]+"\s*$',
        f'THEME = "catppuccin_{flavor}"',
    )


def apply_theme_nushell(dotfiles_copy: Path, flavor: str, accent: str) -> bool:
    del accent
    config_file = dotfiles_copy / "nushell" / "config.nu"
    if not config_file.exists() or not config_file.is_file():
        return False

    original = config_file.read_text(encoding="utf-8")
    updated = original

    # Replace any active theme source line (catppuccin or tokyo-night variants).
    updated, count = re.subn(
        r"^\s*source\s+\./themes/[a-z0-9_-]+\.nu\s*$",
        f"source ./themes/catppuccin-{flavor}.nu",
        updated,
        flags=re.MULTILINE,
    )

    # If no active theme source was found, inject one near the end.
    if count == 0:
        updated = updated.rstrip() + f"\n\nsource ./themes/catppuccin-{flavor}.nu\n"

    if updated == original:
        return False

    config_file.write_text(updated, encoding="utf-8")
    return True


def apply_theme_television(dotfiles_copy: Path, flavor: str, accent: str) -> bool:
    del flavor
    del accent
    config_file = dotfiles_copy / "television" / "config.toml"
    return replace_file_regex(
        config_file,
        r'^\s*theme\s*=\s*"[^"]+"\s*$',
        'theme = "catppuccin"',
    )


def apply_theme_zsh(dotfiles_copy: Path, flavor: str, accent: str) -> bool:
    zsh_file = dotfiles_copy / "zsh" / ".zshrc"
    if not zsh_file.exists() or not zsh_file.is_file():
        return False

    content = zsh_file.read_text(encoding="utf-8")
    content = re.sub(
        r"^\s*export STYLE_OS_CATPPUCCIN_FLAVOR=.*$\n?", "", content, flags=re.MULTILINE
    )
    content = re.sub(
        r"^\s*export STYLE_OS_CATPPUCCIN_ACCENT=.*$\n?", "", content, flags=re.MULTILINE
    )

    marker = "export SHELL=/bin/zsh"
    insert = (
        'export STYLE_OS_CATPPUCCIN_FLAVOR="' + flavor + '"\n'
        'export STYLE_OS_CATPPUCCIN_ACCENT="' + accent + '"\n'
    )
    if marker in content:
        updated = content.replace(marker, f"{marker}\n{insert}", 1)
    else:
        updated = insert + "\n" + content

    if updated == zsh_file.read_text(encoding="utf-8"):
        return False
    zsh_file.write_text(updated, encoding="utf-8")
    return True


def apply_theme_yazi(dotfiles_copy: Path, flavor: str, accent: str) -> bool:
    del accent
    changed_any = False

    theme_file = dotfiles_copy / "yazi" / "theme.toml"
    init_file = dotfiles_copy / "yazi" / "init.lua"

    changed_any |= replace_file_regex(
        theme_file,
        r'^\s*use\s*=\s*"catppuccin-[a-z]+"\s*$',
        f'use = "catppuccin-{flavor}"',
    )
    changed_any |= replace_file_regex(
        theme_file,
        r'^\s*dark\s*=\s*"catppuccin-[a-z]+"\s*$',
        f'dark = "catppuccin-{flavor}"',
    )
    changed_any |= replace_file_regex(
        init_file,
        r'require\("yatline-catppuccin"\):setup\("[a-z]+"\)',
        f'require("yatline-catppuccin"):setup("{flavor}")',
    )

    return changed_any


def _copy_missing_file(src: Path, dst: Path) -> bool:
    if dst.exists() or dst.is_symlink() or not src.exists() or not src.is_file():
        return False
    shutil.copy2(src, dst)
    return True


def _copy_missing_dir(src: Path, dst: Path) -> bool:
    if dst.exists() or dst.is_symlink() or not src.exists() or not src.is_dir():
        return False
    shutil.copytree(src, dst)
    return True


def generate_catppuccin_theme_assets(dotfiles_copy: Path) -> None:
    # sketchybar: ensure catppuccin_<flavor>.lua exists for all flavors
    sketchy_themes_dir = dotfiles_copy / "sketchybar" / "themes"
    if sketchy_themes_dir.exists() and sketchy_themes_dir.is_dir():
        for flavor in CATPPUCCIN_FLAVORS:
            dst = sketchy_themes_dir / f"catppuccin_{flavor}.lua"
            if dst.exists():
                continue
            base = sketchy_themes_dir / (
                "catppuccin_latte.lua" if flavor == "latte" else "catppuccin_mocha.lua"
            )
            if _copy_missing_file(base, dst):
                log_info(f"Generated sketchybar theme asset: {dst.name}")

    # nushell: ensure themes/catppuccin-<flavor>.nu exists for all flavors
    nushell_themes_dir = dotfiles_copy / "nushell" / "themes"
    if nushell_themes_dir.exists() and nushell_themes_dir.is_dir():
        for flavor in CATPPUCCIN_FLAVORS:
            dst = nushell_themes_dir / f"catppuccin-{flavor}.nu"
            if dst.exists():
                continue
            base = nushell_themes_dir / (
                "catppuccin-latte.nu" if flavor == "latte" else "catppuccin-mocha.nu"
            )
            if _copy_missing_file(base, dst):
                log_info(f"Generated nushell theme asset: {dst.name}")

    # yazi: ensure flavors/catppuccin-<flavor>.yazi exists for all flavors
    yazi_flavors_dir = dotfiles_copy / "yazi" / "flavors"
    if yazi_flavors_dir.exists() and yazi_flavors_dir.is_dir():
        for flavor in CATPPUCCIN_FLAVORS:
            dst = yazi_flavors_dir / f"catppuccin-{flavor}.yazi"
            if dst.exists():
                continue

            base = yazi_flavors_dir / "catppuccin-mocha.yazi"
            if _copy_missing_dir(base, dst):
                log_info(f"Generated yazi theme asset: {dst.name}")

                # normalize internal flavor references
                flavor_file = dst / "flavor.toml"
                tmtheme_file = dst / "tmtheme.xml"
                replace_file_regex(
                    flavor_file,
                    r"catppuccin-[a-z]+",
                    f"catppuccin-{flavor}",
                )
                replace_file_regex(
                    tmtheme_file,
                    r"catppuccin-[a-z]+",
                    f"catppuccin-{flavor}",
                )
                replace_file_regex(
                    tmtheme_file,
                    r"Catppuccin\s+[A-Za-z]+",
                    f"Catppuccin {flavor.capitalize()}",
                )


THEME_APPLIERS: dict[str, Callable[[Path, str, str], bool]] = {
    "ghostty": lambda path, flavor, accent: apply_theme_ghostty(path, flavor),
    "nvim": apply_theme_nvim,
    "sketchybar": apply_theme_sketchybar,
    "nushell": apply_theme_nushell,
    "television": apply_theme_television,
    "yazi": apply_theme_yazi,
    "zsh": apply_theme_zsh,
}


def discover_theme_supported_apps(dotfiles_dir: Path) -> list[str]:
    result: list[str] = []
    for app_name in sorted(THEME_APPLIERS):
        source_name = APP_SOURCE_PATHS.get(app_name, app_name)
        entry = dotfiles_dir / source_name
        if entry.exists() or entry.is_symlink():
            result.append(app_name)
    return result


def _rmtree_onexc(func, path, exc_info) -> None:
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        func(path)
    except Exception:
        raise exc_info


def remove_path_safe(path: Path) -> bool:
    try:
        if path.is_symlink() or path.is_file():
            path.unlink(missing_ok=True)
            return True
        if path.is_dir():
            shutil.rmtree(path, onexc=_rmtree_onexc)
            return True
        return True
    except Exception as error:
        log_warn(f"Не удалось удалить {path}: {error}")
        return False


def ensure_working_copy(
    dotfiles_dir: Path, copy_path: Path, dry_run: bool, recreate: bool = False
) -> Path:
    copy_path = copy_path.expanduser().resolve()
    supported_apps = set(discover_theme_supported_apps(dotfiles_dir))

    if dry_run:
        if recreate:
            log_info(f"[dry-run] recreate copy: {copy_path}")
        elif not copy_path.exists():
            log_info(f"[dry-run] create copy: {dotfiles_dir} -> {copy_path}")
        else:
            log_info(f"[dry-run] use existing copy: {copy_path}")
        return copy_path

    if recreate and copy_path.exists():
        if remove_path_safe(copy_path):
            log_info(f"Старая копия удалена: {copy_path}")
        else:
            raise RuntimeError(
                f"Не удалось пересоздать копию. Удали вручную: {copy_path}"
            )

    if not copy_path.exists():
        ensure_dir(copy_path.parent, dry_run=False)
        copy_path.mkdir(parents=True, exist_ok=True)
        for app_name in sorted(supported_apps):
            src = dotfiles_dir / APP_SOURCE_PATHS.get(app_name, app_name)
            dst = copy_path / app_name
            if src.is_dir():
                shutil.copytree(src, dst)
            elif src.is_file():
                shutil.copy2(src, dst)
        log_info(f"Создана копия dotfiles: {copy_path}")
    else:
        for child in copy_path.iterdir():
            if child.name not in supported_apps:
                remove_path_safe(child)

        for app_name in sorted(supported_apps):
            src = dotfiles_dir / APP_SOURCE_PATHS.get(app_name, app_name)
            dst = copy_path / app_name
            if dst.exists() or dst.is_symlink():
                continue
            if src.is_dir():
                shutil.copytree(src, dst)
            elif src.is_file():
                shutil.copy2(src, dst)

        log_info(f"Используется существующая копия: {copy_path}")

    return copy_path


def apply_theme_to_copy(
    dotfiles_copy: Path, selected_apps: list[str], theme: str, accent: str
) -> None:
    selected_flavor = theme.replace("catppuccin-", "")

    def normalize_for_app(app_name: str, flavor: str, accent_name: str) -> tuple[str, str, str | None]:
        if app_name in {"sketchybar", "television", "ghostty"} and accent_name != "default":
            return flavor, "default", f"{app_name} does not use accent, accent ignored"

        return flavor, accent_name, None

    for app in selected_apps:
        handler = THEME_APPLIERS.get(app)
        if handler is None:
            continue

        app_flavor, app_accent, note = normalize_for_app(app, selected_flavor, accent)
        if note:
            log_info(note)

        changed = handler(dotfiles_copy, app_flavor, app_accent)
        if changed:
            log_info(f"Тема catppuccin-{app_flavor} ({app_accent}) применена для {app}")
        else:
            log_info(f"Тема для {app} уже актуальна или изменений не требуется")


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
        backup_path = (
            backup_dir / f"{destination.name}.{dt.datetime.now().strftime('%H%M%S')}"
        )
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
    selected_app_names: list[str],
    config_dir: Path,
    backup_dir: Path,
    force: bool,
    dry_run: bool,
) -> int:
    ensure_dir(config_dir, dry_run)
    linked_count = 0

    for app_name in sorted(set(selected_app_names)):
        source = source_dotfiles_dir / app_name
        if not dry_run and not (source.exists() or source.is_symlink()):
            log_warn(f"Skip (source missing): {source}")
            continue

        destination = config_dir / app_name
        if destination.exists() or destination.is_symlink():
            if is_same_symlink(destination, source):
                log_info(f"Skip (already linked): {destination}")
                continue
            if not force:
                log_warn(f"Skip (exists, use --force): {destination}")
                continue
            backup_existing(destination, backup_dir, dry_run)

        create_symlink(source, destination, dry_run)
        linked_count += 1

    return linked_count


def run_workflow(
    dotfiles_dir: Path,
    config_dir: Path,
    copy_path: Path,
    source_mode: str,
    apps: list[str],
    theme: str,
    accent: str,
    force: bool,
    dry_run: bool,
    backup_dir: Path | None,
    recreate_copy: bool = False,
) -> tuple[int, Path | None]:
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    effective_backup = backup_dir or (config_dir / f".backup-dotfiles-{timestamp}")

    source_for_linking = dotfiles_dir
    created_copy: Path | None = None
    if source_mode == "copy":
        source_for_linking = ensure_working_copy(
            dotfiles_dir, copy_path, dry_run, recreate=recreate_copy
        )
        created_copy = source_for_linking
        if not dry_run:
            generate_catppuccin_theme_assets(source_for_linking)
            apply_theme_to_copy(source_for_linking, apps, theme, accent)
        else:
            log_info(
                f"[dry-run] theme apply skipped (theme: {theme}, accent: {accent})"
            )

    log_info(f"Dotfiles source: {source_for_linking}")
    log_info(f"Config path:     {config_dir}")
    log_info(f"Copy path:       {copy_path}")
    log_info(f"Apps selected:   {', '.join(apps)}")
    if dry_run:
        log_info("Dry run mode enabled")

    linked_count = link_selected_apps(
        source_dotfiles_dir=source_for_linking,
        selected_app_names=apps,
        config_dir=config_dir,
        backup_dir=effective_backup,
        force=force,
        dry_run=dry_run,
    )
    return linked_count, created_copy


def run_cli(args: argparse.Namespace) -> int:
    try:
        dotfiles_dir = resolve_dotfiles_path(args.dotfiles_path)
    except FileNotFoundError as error:
        log_error(str(error))
        return 1

    supported_apps = discover_theme_supported_apps(dotfiles_dir)
    if not supported_apps:
        log_error("Не найдено приложений с поддержкой тем")
        return 1

    source_mode = args.source_mode
    if source_mode is None:
        print("\nВыбери режим переноса:")
        print("  [1] Из оригинальных dotfiles -> ~/.config")
        print("  [2] Из копии (с применением темы) -> ~/.config")
        while True:
            selected = input("Выбор (1/2): ").strip()
            if selected == "1":
                source_mode = "original"
                break
            if selected == "2":
                source_mode = "copy"
                break
            log_warn("Нужно выбрать 1 или 2")

    if args.apps:
        wanted = [x.strip().lower() for x in args.apps.split(",") if x.strip()]
        unknown = [x for x in wanted if x not in supported_apps]
        if unknown:
            log_error(f"Unsupported apps: {', '.join(unknown)}")
            return 1
        selected_apps = wanted
    else:
        print("\nДоступные приложения (только с поддержкой тем):")
        for i, app in enumerate(supported_apps, start=1):
            print(f"  [{i}] {app}")
        print("  [a] all")
        raw = input("Выбери по номерам (например: 1,2) или a: ").strip().lower()
        if raw == "a":
            selected_apps = list(supported_apps)
        else:
            try:
                indexes = sorted({int(x.strip()) for x in raw.split(",") if x.strip()})
                selected_apps = [supported_apps[i - 1] for i in indexes]
            except Exception:
                log_error("Неверный выбор приложений")
                return 1

    if not selected_apps:
        log_error("Нужно выбрать хотя бы одно приложение")
        return 1

    theme = args.theme or "catppuccin-mocha"
    accent = args.accent or "default"
    if source_mode == "copy" and args.theme is None:
        print("\nCatppuccin flavor:")
        for i, f in enumerate(CATPPUCCIN_FLAVORS, start=1):
            print(f"  [{i}] catppuccin-{f}")
        chosen = input("Выбор: ").strip()
        try:
            theme = f"catppuccin-{CATPPUCCIN_FLAVORS[int(chosen) - 1]}"
        except Exception:
            log_error("Неверный выбор темы")
            return 1

    if source_mode == "copy" and args.accent is None:
        print("\nCatppuccin accent:")
        for i, a in enumerate(CATPPUCCIN_ACCENTS, start=1):
            print(f"  [{i}] {a}")
        chosen_accent = input("Выбор (Enter = default): ").strip()
        if chosen_accent:
            try:
                accent = CATPPUCCIN_ACCENTS[int(chosen_accent) - 1]
            except Exception:
                log_error("Неверный выбор accent")
                return 1

    linked_count, created_copy = run_workflow(
        dotfiles_dir=dotfiles_dir,
        config_dir=args.config_path.expanduser().resolve(),
        copy_path=args.copy_path.expanduser().resolve(),
        source_mode=source_mode,
        apps=selected_apps,
        theme=theme,
        accent=accent,
        force=args.force,
        dry_run=args.dry_run,
        backup_dir=args.backup_dir.expanduser().resolve() if args.backup_dir else None,
        recreate_copy=args.recreate_copy,
    )
    log_info(f"Done. Created links: {linked_count}")
    if created_copy is not None:
        log_info(f"Copy path: {created_copy}")
    return 0


def run_qt_gui(args: argparse.Namespace) -> int:
    from PySide6.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QButtonGroup,
        QCheckBox,
        QComboBox,
        QFileDialog,
        QFormLayout,
        QGroupBox,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QRadioButton,
        QVBoxLayout,
        QWidget,
    )

    class StyleOSWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("Style-OS")
            self.resize(760, 620)

            try:
                dotfiles_default = resolve_dotfiles_path(args.dotfiles_path)
            except FileNotFoundError:
                dotfiles_default = DEFAULT_DOTFILES_PATH

            self.dotfiles_input = QLineEdit(str(dotfiles_default))
            self.config_input = QLineEdit(str(args.config_path.expanduser().resolve()))
            self.copies_input = QLineEdit(str(args.copy_path.expanduser().resolve()))
            self.theme_combo = QComboBox()
            self.theme_combo.addItems([f"catppuccin-{f}" for f in CATPPUCCIN_FLAVORS])
            if args.theme:
                self.theme_combo.setCurrentText(args.theme)
            self.accent_combo = QComboBox()
            self.accent_combo.addItems(list(CATPPUCCIN_ACCENTS))
            self.accent_combo.setCurrentText(args.accent or "default")

            self.force_check = QCheckBox("Force (backup existing)")
            self.force_check.setChecked(args.force)
            self.dry_run_check = QCheckBox("Dry run")
            self.dry_run_check.setChecked(args.dry_run)

            self.mode_group = QButtonGroup(self)
            self.mode_original = QRadioButton("Original dotfiles -> ~/.config")
            self.mode_copy = QRadioButton("Copy + apply theme -> ~/.config")
            self.mode_group.addButton(self.mode_original)
            self.mode_group.addButton(self.mode_copy)
            if (args.source_mode or "copy") == "original":
                self.mode_original.setChecked(True)
            else:
                self.mode_copy.setChecked(True)

            self.apps_list = QListWidget()
            self.apps_list.setSelectionMode(
                QAbstractItemView.SelectionMode.MultiSelection
            )
            self.copy_result_label = QLabel("-")
            self._build_ui()
            self.refresh_apps()

        def _browse_folder(self, target: QLineEdit) -> None:
            path = QFileDialog.getExistingDirectory(
                self, "Choose folder", target.text() or str(Path.home())
            )
            if path:
                target.setText(path)

        def _build_ui(self) -> None:
            central = QWidget(self)
            root = QVBoxLayout(central)

            form = QFormLayout()
            row1 = QHBoxLayout()
            row1.addWidget(self.dotfiles_input)
            btn1 = QPushButton("Browse")
            btn1.clicked.connect(lambda: self._browse_folder(self.dotfiles_input))
            row1.addWidget(btn1)
            form.addRow("Dotfiles path", row1)

            row2 = QHBoxLayout()
            row2.addWidget(self.config_input)
            btn2 = QPushButton("Browse")
            btn2.clicked.connect(lambda: self._browse_folder(self.config_input))
            row2.addWidget(btn2)
            form.addRow("Config path", row2)

            row3 = QHBoxLayout()
            row3.addWidget(self.copies_input)
            btn3 = QPushButton("Browse")
            btn3.clicked.connect(lambda: self._browse_folder(self.copies_input))
            row3.addWidget(btn3)
            form.addRow("Copy path (copied_dotfiles)", row3)

            root.addLayout(form)

            mode_box = QGroupBox("Source mode")
            mode_layout = QVBoxLayout(mode_box)
            mode_layout.addWidget(self.mode_original)
            mode_layout.addWidget(self.mode_copy)
            root.addWidget(mode_box)

            theme_row = QHBoxLayout()
            theme_row.addWidget(QLabel("Catppuccin theme"))
            theme_row.addWidget(self.theme_combo)
            theme_row.addWidget(QLabel("Accent"))
            theme_row.addWidget(self.accent_combo)
            root.addLayout(theme_row)

            apps_box = QGroupBox("Apps (only style-supported)")
            apps_layout = QVBoxLayout(apps_box)
            apps_layout.addWidget(self.apps_list)
            apps_btns = QHBoxLayout()
            refresh_btn = QPushButton("Refresh apps")
            refresh_btn.clicked.connect(self.refresh_apps)
            select_all_btn = QPushButton("Select all")
            select_all_btn.clicked.connect(lambda: self._set_all_apps_selected(True))
            clear_btn = QPushButton("Clear")
            clear_btn.clicked.connect(lambda: self._set_all_apps_selected(False))
            apps_btns.addWidget(refresh_btn)
            apps_btns.addWidget(select_all_btn)
            apps_btns.addWidget(clear_btn)
            apps_layout.addLayout(apps_btns)
            root.addWidget(apps_box, stretch=1)

            options_row = QHBoxLayout()
            options_row.addWidget(self.force_check)
            options_row.addWidget(self.dry_run_check)
            root.addLayout(options_row)

            copy_row = QHBoxLayout()
            copy_row.addWidget(QLabel("Last copy path:"))
            copy_row.addWidget(self.copy_result_label, stretch=1)
            open_copy_btn = QPushButton("Open copy folder")
            open_copy_btn.clicked.connect(self.open_copy_folder)
            copy_row.addWidget(open_copy_btn)
            open_project_copies_btn = QPushButton("Open project copies")
            open_project_copies_btn.clicked.connect(self.open_project_copies_folder)
            copy_row.addWidget(open_project_copies_btn)
            root.addLayout(copy_row)

            action_row = QHBoxLayout()
            recreate_btn = QPushButton("Create/Recreate copy")
            recreate_btn.clicked.connect(self.recreate_copy)
            run_btn = QPushButton("Run")
            run_btn.clicked.connect(self.run_action)
            action_row.addStretch(1)
            action_row.addWidget(recreate_btn)
            action_row.addWidget(run_btn)
            root.addLayout(action_row)

            self.setCentralWidget(central)

        def _set_all_apps_selected(self, selected: bool) -> None:
            for i in range(self.apps_list.count()):
                item = self.apps_list.item(i)
                item.setSelected(selected)

        def refresh_apps(self) -> None:
            self.apps_list.clear()
            path = Path(self.dotfiles_input.text()).expanduser().resolve()
            apps = discover_theme_supported_apps(path) if path.exists() else []
            for app in apps:
                item = QListWidgetItem(app)
                self.apps_list.addItem(item)
                item.setSelected(True)

        def selected_apps(self) -> list[str]:
            return [item.text() for item in self.apps_list.selectedItems()]

        def source_mode(self) -> str:
            return "original" if self.mode_original.isChecked() else "copy"

        def open_copy_folder(self) -> None:
            target = self.copy_result_label.text().strip()
            if not target or target == "-":
                target = self.copies_input.text().strip()
            path = Path(target).expanduser().resolve()
            if not path.exists():
                QMessageBox.warning(self, "Style-OS", f"Path does not exist:\n{path}")
                return
            subprocess.run(["open", str(path)], check=False)

        def open_project_copies_folder(self) -> None:
            path = Path(self.copies_input.text()).expanduser().resolve()
            if not path.exists():
                QMessageBox.warning(self, "Style-OS", f"Path does not exist:\n{path}")
                return
            subprocess.run(["open", str(path)], check=False)

        def recreate_copy(self) -> None:
            try:
                dotfiles_dir = Path(self.dotfiles_input.text()).expanduser().resolve()
                copy_path = Path(self.copies_input.text()).expanduser().resolve()
                if not dotfiles_dir.exists() or not dotfiles_dir.is_dir():
                    QMessageBox.critical(
                        self, "Style-OS", f"Dotfiles path не найден:\n{dotfiles_dir}"
                    )
                    return

                ensure_working_copy(
                    dotfiles_dir=dotfiles_dir,
                    copy_path=copy_path,
                    dry_run=self.dry_run_check.isChecked(),
                    recreate=True,
                )
                self.copy_result_label.setText(str(copy_path))
                QMessageBox.information(
                    self, "Style-OS", f"Copy recreated:\n{copy_path}"
                )
            except Exception as error:
                QMessageBox.critical(self, "Style-OS", str(error))

        def run_action(self) -> None:
            try:
                dotfiles_dir = Path(self.dotfiles_input.text()).expanduser().resolve()
                config_dir = Path(self.config_input.text()).expanduser().resolve()
                copy_path = Path(self.copies_input.text()).expanduser().resolve()
                selected_apps = self.selected_apps()

                if not dotfiles_dir.exists() or not dotfiles_dir.is_dir():
                    QMessageBox.critical(
                        self, "Style-OS", f"Dotfiles path не найден:\n{dotfiles_dir}"
                    )
                    return
                if not selected_apps:
                    QMessageBox.critical(
                        self, "Style-OS", "Выбери хотя бы одно приложение"
                    )
                    return

                if self.source_mode() == "copy":
                    confirm = QMessageBox.question(
                        self,
                        "Confirm",
                        "Применить стиль к copied_dotfiles и создать ссылки в ~/.config?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    if confirm != QMessageBox.StandardButton.Yes:
                        return

                linked_count, created_copy = run_workflow(
                    dotfiles_dir=dotfiles_dir,
                    config_dir=config_dir,
                    copy_path=copy_path,
                    source_mode=self.source_mode(),
                    apps=selected_apps,
                    theme=self.theme_combo.currentText(),
                    accent=self.accent_combo.currentText(),
                    force=self.force_check.isChecked(),
                    dry_run=self.dry_run_check.isChecked(),
                    backup_dir=args.backup_dir.expanduser().resolve()
                    if args.backup_dir
                    else None,
                    recreate_copy=False,
                )

                if created_copy:
                    self.copy_result_label.setText(str(created_copy))

                QMessageBox.information(
                    self, "Style-OS", f"Done. Created links: {linked_count}"
                )
            except Exception as error:
                QMessageBox.critical(self, "Style-OS", str(error))

    app = QApplication.instance() or QApplication(sys.argv)
    window = StyleOSWindow()
    window.show()
    app.exec()
    return 0


def run_gui(args: argparse.Namespace) -> int:
    try:
        return run_qt_gui(args)
    except Exception as error:
        log_warn(f"Qt GUI unavailable: {error}")

    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except Exception as error:
        if platform.system().lower() == "darwin":
            log_warn(f"Tk GUI unavailable ({error}), switching to macOS dialog UI")
            return run_macos_dialog_ui(args)
        log_error(f"GUI unavailable: {error}")
        return 1

    try:
        dotfiles_dir_default = resolve_dotfiles_path(args.dotfiles_path)
    except FileNotFoundError:
        dotfiles_dir_default = DEFAULT_DOTFILES_PATH

    root = tk.Tk()
    root.title("Style-OS")
    root.geometry("620x560")
    root.resizable(False, False)

    dotfiles_var = tk.StringVar(value=str(dotfiles_dir_default))
    config_var = tk.StringVar(value=str(args.config_path.expanduser().resolve()))
    copies_var = tk.StringVar(value=str(args.copy_path.expanduser().resolve()))
    source_mode_var = tk.StringVar(value=args.source_mode or "copy")
    theme_var = tk.StringVar(value=args.theme or "catppuccin-mocha")
    accent_var = tk.StringVar(value=args.accent or "default")
    force_var = tk.BooleanVar(value=args.force)
    dry_run_var = tk.BooleanVar(value=args.dry_run)
    copy_result_var = tk.StringVar(value="")

    def browse_dir(target_var: tk.StringVar) -> None:
        selected = filedialog.askdirectory(
            initialdir=target_var.get() or str(Path.home())
        )
        if selected:
            target_var.set(selected)

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(frame, text="Dotfiles path").pack(anchor=tk.W)
    row1 = ttk.Frame(frame)
    row1.pack(fill=tk.X, pady=(0, 8))
    ttk.Entry(row1, textvariable=dotfiles_var).pack(
        side=tk.LEFT, fill=tk.X, expand=True
    )
    ttk.Button(row1, text="Browse", command=lambda: browse_dir(dotfiles_var)).pack(
        side=tk.LEFT, padx=(8, 0)
    )

    ttk.Label(frame, text="Config path").pack(anchor=tk.W)
    row2 = ttk.Frame(frame)
    row2.pack(fill=tk.X, pady=(0, 8))
    ttk.Entry(row2, textvariable=config_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
    ttk.Button(row2, text="Browse", command=lambda: browse_dir(config_var)).pack(
        side=tk.LEFT, padx=(8, 0)
    )

    ttk.Label(frame, text="Copy path (copied_dotfiles)").pack(anchor=tk.W)
    row3 = ttk.Frame(frame)
    row3.pack(fill=tk.X, pady=(0, 8))
    ttk.Entry(row3, textvariable=copies_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
    ttk.Button(row3, text="Browse", command=lambda: browse_dir(copies_var)).pack(
        side=tk.LEFT, padx=(8, 0)
    )

    mode_box = ttk.LabelFrame(frame, text="Source mode", padding=8)
    mode_box.pack(fill=tk.X, pady=(4, 8))
    ttk.Radiobutton(
        mode_box,
        text="Original dotfiles -> ~/.config",
        variable=source_mode_var,
        value="original",
    ).pack(anchor=tk.W)
    ttk.Radiobutton(
        mode_box,
        text="Copy + apply theme -> ~/.config",
        variable=source_mode_var,
        value="copy",
    ).pack(anchor=tk.W)

    ttk.Label(frame, text="Catppuccin theme").pack(anchor=tk.W)
    theme_combo = ttk.Combobox(
        frame,
        textvariable=theme_var,
        values=[f"catppuccin-{f}" for f in CATPPUCCIN_FLAVORS],
        state="readonly",
    )
    theme_combo.pack(fill=tk.X, pady=(0, 8))

    ttk.Label(frame, text="Catppuccin accent").pack(anchor=tk.W)
    accent_combo = ttk.Combobox(
        frame,
        textvariable=accent_var,
        values=list(CATPPUCCIN_ACCENTS),
        state="readonly",
    )
    accent_combo.pack(fill=tk.X, pady=(0, 8))

    app_box = ttk.LabelFrame(frame, text="Apps (only style-supported)", padding=8)
    app_box.pack(fill=tk.BOTH, expand=True, pady=(4, 8))

    apps_container = ttk.Frame(app_box)
    apps_container.pack(fill=tk.BOTH, expand=True)

    app_vars: dict[str, tk.BooleanVar] = {}

    def refresh_apps() -> None:
        for child in apps_container.winfo_children():
            child.destroy()
        app_vars.clear()

        path = Path(dotfiles_var.get()).expanduser().resolve()
        apps = discover_theme_supported_apps(path) if path.exists() else []
        if not apps:
            ttk.Label(
                apps_container,
                text="Нет приложений с поддержкой тем (сейчас: nvim, ghostty)",
            ).pack(anchor=tk.W)
            return

        for app in apps:
            var = tk.BooleanVar(value=True)
            app_vars[app] = var
            ttk.Checkbutton(apps_container, text=app, variable=var).pack(anchor=tk.W)

    def set_all_apps(selected: bool) -> None:
        for var in app_vars.values():
            var.set(selected)

    refresh_apps()
    apps_actions = ttk.Frame(frame)
    apps_actions.pack(anchor=tk.W, pady=(0, 8))
    ttk.Button(apps_actions, text="Refresh apps", command=refresh_apps).pack(side=tk.LEFT)
    ttk.Button(apps_actions, text="All", command=lambda: set_all_apps(True)).pack(side=tk.LEFT, padx=(8, 0))
    ttk.Button(apps_actions, text="Clear", command=lambda: set_all_apps(False)).pack(side=tk.LEFT, padx=(8, 0))

    opts = ttk.Frame(frame)
    opts.pack(fill=tk.X, pady=(0, 8))
    ttk.Checkbutton(opts, text="Force (backup existing)", variable=force_var).pack(
        side=tk.LEFT
    )
    ttk.Checkbutton(opts, text="Dry run", variable=dry_run_var).pack(
        side=tk.LEFT, padx=(12, 0)
    )

    result_box = ttk.LabelFrame(frame, text="Last copy path", padding=8)
    result_box.pack(fill=tk.X, pady=(0, 8))
    ttk.Label(result_box, textvariable=copy_result_var).pack(anchor=tk.W)

    def open_copy_folder() -> None:
        target = copy_result_var.get() or copies_var.get()
        path = Path(target).expanduser().resolve()
        if not path.exists():
            messagebox.showwarning("Style-OS", f"Path does not exist:\n{path}")
            return
        subprocess.run(["open", str(path)], check=False)

    def open_project_copies_folder() -> None:
        path = Path(copies_var.get()).expanduser().resolve()
        if not path.exists():
            messagebox.showwarning("Style-OS", f"Path does not exist:\n{path}")
            return
        subprocess.run(["open", str(path)], check=False)

    def recreate_copy() -> None:
        try:
            dotfiles_dir = Path(dotfiles_var.get()).expanduser().resolve()
            copy_path = Path(copies_var.get()).expanduser().resolve()
            if not dotfiles_dir.exists() or not dotfiles_dir.is_dir():
                messagebox.showerror(
                    "Style-OS", f"Dotfiles path не найден:\n{dotfiles_dir}"
                )
                return
            ensure_working_copy(
                dotfiles_dir=dotfiles_dir,
                copy_path=copy_path,
                dry_run=dry_run_var.get(),
                recreate=True,
            )
            copy_result_var.set(str(copy_path))
            messagebox.showinfo("Style-OS", f"Copy recreated:\n{copy_path}")
        except Exception as error:
            messagebox.showerror("Style-OS", str(error))

    def run_action() -> None:
        try:
            dotfiles_dir = Path(dotfiles_var.get()).expanduser().resolve()
            config_dir = Path(config_var.get()).expanduser().resolve()
            copy_path = Path(copies_var.get()).expanduser().resolve()
            selected_apps = [name for name, var in app_vars.items() if var.get()]
            if not selected_apps:
                messagebox.showerror("Style-OS", "Выбери хотя бы одно приложение")
                return
            if not dotfiles_dir.exists() or not dotfiles_dir.is_dir():
                messagebox.showerror(
                    "Style-OS", f"Dotfiles path не найден:\n{dotfiles_dir}"
                )
                return

            if source_mode_var.get() == "copy":
                confirmed = messagebox.askyesno(
                    "Confirm",
                    "Применить стиль к copied_dotfiles и создать ссылки в ~/.config?",
                )
                if not confirmed:
                    return

            linked_count, created_copy = run_workflow(
                dotfiles_dir=dotfiles_dir,
                config_dir=config_dir,
                copy_path=copy_path,
                source_mode=source_mode_var.get(),
                apps=selected_apps,
                theme=theme_var.get(),
                accent=accent_var.get(),
                force=force_var.get(),
                dry_run=dry_run_var.get(),
                backup_dir=None,
                recreate_copy=False,
            )

            if created_copy is not None:
                copy_result_var.set(str(created_copy))
            messagebox.showinfo("Style-OS", f"Done. Created links: {linked_count}")
        except Exception as error:
            messagebox.showerror("Style-OS", str(error))

    actions = ttk.Frame(frame)
    actions.pack(fill=tk.X)
    ttk.Button(actions, text="Run", command=run_action).pack(side=tk.LEFT)
    ttk.Button(actions, text="Create/Recreate copy", command=recreate_copy).pack(
        side=tk.LEFT, padx=(8, 0)
    )
    ttk.Button(actions, text="Open copy folder", command=open_copy_folder).pack(
        side=tk.LEFT, padx=(8, 0)
    )
    ttk.Button(
        actions, text="Open project copies", command=open_project_copies_folder
    ).pack(side=tk.LEFT, padx=(8, 0))

    root.mainloop()
    return 0


def _osascript(script: str) -> str:
    result = subprocess.run(
        ["osascript", "-e", script], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "osascript failed")
    return result.stdout.strip()


def _choose_from_list(
    items: list[str], prompt: str, multiple: bool = False
) -> list[str]:
    quoted_items = ", ".join(f'"{item}"' for item in items)
    multiple_flag = "true" if multiple else "false"
    script = (
        f"set selectedItems to choose from list {{{quoted_items}}} "
        f'with prompt "{prompt}" with multiple selections allowed {multiple_flag}\n'
        "if selectedItems is false then\n"
        '  return ""\n'
        "end if\n"
        'set AppleScript\'s text item delimiters to "|||"\n'
        "return selectedItems as text"
    )
    raw = _osascript(script)
    if not raw:
        return []
    return [x.strip() for x in raw.split("|||") if x.strip()]


def _choose_folder(default_path: Path, prompt: str) -> Path | None:
    escaped_prompt = prompt.replace('"', '\\"')
    script = (
        "try\n"
        f'  set chosenFolder to choose folder with prompt "{escaped_prompt}" default location POSIX file "{str(default_path)}"\n'
        "  return POSIX path of chosenFolder\n"
        "on error number -128\n"
        '  return ""\n'
        "end try"
    )
    raw = _osascript(script)
    if not raw:
        return None
    return Path(raw).expanduser().resolve()


def run_macos_dialog_ui(args: argparse.Namespace) -> int:
    try:
        dotfiles_default = resolve_dotfiles_path(args.dotfiles_path)
    except FileNotFoundError:
        dotfiles_default = DEFAULT_DOTFILES_PATH

    dotfiles_dir = _choose_folder(dotfiles_default, "Выбери папку dotfiles")
    if dotfiles_dir is None:
        log_warn("Cancelled")
        return 1

    config_dir = _choose_folder(
        args.config_path.expanduser().resolve(), "Выбери папку ~/.config"
    )
    if config_dir is None:
        log_warn("Cancelled")
        return 1

    copy_path = _choose_folder(
        args.copy_path.expanduser().resolve(), "Выбери папку copied_dotfiles"
    )
    if copy_path is None:
        log_warn("Cancelled")
        return 1

    supported_apps = discover_theme_supported_apps(dotfiles_dir)
    if not supported_apps:
        log_error("Не найдено приложений с поддержкой тем")
        return 1

    source_mode_pick = _choose_from_list(
        ["original", "copy"],
        "Режим: original (без копии) или copy (создать копию + применить тему)",
        multiple=False,
    )
    if not source_mode_pick:
        log_warn("Cancelled")
        return 1
    source_mode = source_mode_pick[0]

    selected_apps = _choose_from_list(
        supported_apps, "Выбери приложения", multiple=True
    )
    if not selected_apps:
        log_warn("Нужно выбрать хотя бы одно приложение")
        return 1

    theme = args.theme or "catppuccin-mocha"
    accent = args.accent or "default"
    if source_mode == "copy" and args.theme is None:
        theme_pick = _choose_from_list(
            [f"catppuccin-{f}" for f in CATPPUCCIN_FLAVORS],
            "Выбери Catppuccin тему",
            multiple=False,
        )
        if not theme_pick:
            log_warn("Cancelled")
            return 1
        theme = theme_pick[0]

    if source_mode == "copy" and args.accent is None:
        accent_pick = _choose_from_list(
            list(CATPPUCCIN_ACCENTS), "Выбери Catppuccin accent", multiple=False
        )
        if accent_pick:
            accent = accent_pick[0]

    linked_count, created_copy = run_workflow(
        dotfiles_dir=dotfiles_dir,
        config_dir=config_dir,
        copy_path=copy_path,
        source_mode=source_mode,
        apps=selected_apps,
        theme=theme,
        accent=accent,
        force=args.force,
        dry_run=args.dry_run,
        backup_dir=args.backup_dir.expanduser().resolve() if args.backup_dir else None,
        recreate_copy=args.recreate_copy,
    )

    if created_copy is not None:
        dialog_result = _osascript(
            f'display dialog "Готово. Ссылок создано: {linked_count}.\\nCopy: {created_copy}" '
            'buttons {"OK", "Open Copy"} default button "OK"'
        )
        if "Open Copy" in dialog_result:
            subprocess.run(["open", str(created_copy)], check=False)

    log_info(f"Done. Created links: {linked_count}")
    if created_copy is not None:
        log_info(f"Copy path: {created_copy}")
    return 0


def main() -> int:
    args = parse_args()
    if args.cli:
        return run_cli(args)
    return run_gui(args)


if __name__ == "__main__":
    sys.exit(main())
