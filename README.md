# Style-OS

The application allows you to choose a style for your operating system.

## First utility: link dotfiles into ~/.config

Script: [scripts/link_dotfiles_to_config.py](scripts/link_dotfiles_to_config.py)

### Usage

- Default path search (`~/dotfiles`): `python3 scripts/link_dotfiles_to_config.py --force`

- Custom dotfiles path: `python3 scripts/link_dotfiles_to_config.py --dotfiles-path ~/my-dotfiles --force`

- Dry run: `python3 scripts/link_dotfiles_to_config.py --dry-run`

By default, if target files already exist in `~/.config`, use `--force` to back them up and replace with symlinks.
