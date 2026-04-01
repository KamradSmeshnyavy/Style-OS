# Style-OS

The application allows you to choose a style for your operating system.

## Dotfiles workflow utility

Script: [scripts/link_dotfiles_to_config.py](scripts/link_dotfiles_to_config.py)

Script supports:

- interactive mode selection
- original dotfiles -> `~/.config`
- copied dotfiles + theme apply -> `~/.config`
- app selection from discovered items (no manual typing required)
- theme selection for copy mode (`catppuccin-mocha`, `tokyonight`)

### Usage

- Interactive flow (recommended): `python3 scripts/link_dotfiles_to_config.py --force`

- Direct mode without prompts (original): `python3 scripts/link_dotfiles_to_config.py --source-mode original --apps nvim,ghostty --force`

- Direct mode without prompts (copy + theme): `python3 scripts/link_dotfiles_to_config.py --source-mode copy --theme tokyonight --apps nvim,ghostty --force`

- Dry run: `python3 scripts/link_dotfiles_to_config.py --dry-run`

By default, if target files already exist in `~/.config`, use `--force` to back them up and replace with symlinks.
