# Style-OS

The application allows you to choose a style for your operating system.

## Dotfiles workflow utility

Script: [scripts/link_dotfiles_to_config.py](scripts/link_dotfiles_to_config.py)

Script supports:

- GUI mode (default)
- mode selection
- original dotfiles -> `~/.config`
- copied dotfiles + theme apply -> `~/.config`
- app selection only for apps with style support (currently `nvim`, `ghostty`, `sketchybar`, `zsh`, `nushell`, `television`, `yazi`)
- Catppuccin flavors only: `latte`, `frappe`, `macchiato`, `mocha`
- Catppuccin accent choice: `default`, `pink`, `blue`, etc.
- one persistent copy folder: `copied_dotfiles` in project root
- `copied_dotfiles` contains only style-supported apps
- app-specific auto-adjustments (accent ignored where unsupported)
- auto-generation of missing Catppuccin flavor assets for supported apps in `copied_dotfiles`
- confirmation prompt before apply+link in copy mode
- GUI button to recreate copy from original dotfiles

### Usage

- Start GUI (recommended): `python3 scripts/link_dotfiles_to_config.py`

- If GUI does not start, install Qt bindings in your venv: `pip install PySide6`

- CLI mode (terminal prompts): `python3 scripts/link_dotfiles_to_config.py --cli --force`

- CLI without prompts (original): `python3 scripts/link_dotfiles_to_config.py --cli --source-mode original --apps nvim,ghostty --force`

- CLI without prompts (copy + Catppuccin flavor): `python3 scripts/link_dotfiles_to_config.py --cli --source-mode copy --theme catppuccin-macchiato --apps nvim,ghostty --force`

- CLI with accent: `python3 scripts/link_dotfiles_to_config.py --cli --source-mode copy --theme catppuccin-mocha --accent pink --apps nvim,ghostty --force`

- Recreate copy (CLI): `python3 scripts/link_dotfiles_to_config.py --cli --source-mode copy --apps nvim --theme catppuccin-mocha --recreate-copy`

- Dry run: `python3 scripts/link_dotfiles_to_config.py --dry-run`

By default, the working copy path is `copied_dotfiles` in the project root.

If target files already exist in `~/.config`, use `--force` to back them up and replace with symlinks.
