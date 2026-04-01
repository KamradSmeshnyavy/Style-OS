return {
  {
    "LazyVim/LazyVim",
    opts = {
      colorscheme = function()
        vim.g.catppuccin_flavour = "mocha"
        vim.g.style_os_catppuccin_accent = "pink"

        local ok_catppuccin, catppuccin = pcall(require, "catppuccin")
        if not ok_catppuccin then
          return
        end

        local selected_accent = vim.g.style_os_catppuccin_accent
        if selected_accent and selected_accent ~= "default" then
          local ok_palettes, palettes = pcall(require, "catppuccin.palettes")
          if ok_palettes then
            local palette = palettes.get_palette(vim.g.catppuccin_flavour)
            if palette and palette[selected_accent] then
              catppuccin.setup({
                color_overrides = {
                  [vim.g.catppuccin_flavour] = {
                    mauve = palette[selected_accent],
                  },
                },
              })
            end
          end
        end

        catppuccin.load()
      end,
    },
  },
  -- add symbols-outline
  {
    "simrat39/symbols-outline.nvim",
    cmd = "SymbolsOutline",
    keys = { { "<leader>cs", "<cmd>SymbolsOutline<cr>", desc = "Symbols Outline" } },
    config = true,
  },

  -- change some telescope options and a keymap to browse plugin files
  {
    "nvim-telescope/telescope.nvim",
    keys = {
      -- add a keymap to browse plugin files
      -- stylua: ignore
      {
        "<leader>fp",
        function() require("telescope.builtin").find_files({ cwd = require("lazy.core.config").options.root }) end,
        desc = "Find Plugin File",
      },
    },
    -- change some options
    opts = {
      defaults = {
        layout_strategy = "horizontal",
        layout_config = { prompt_position = "top" },
        sorting_strategy = "ascending",
        winblend = 0,
      },
    },
  },
  -- add telescope-fzf-native
  {
    "telescope.nvim",
    dependencies = {
      "nvim-telescope/telescope-fzf-native.nvim",
      build = "make",
      config = function()
        require("telescope").load_extension("fzf")
      end,
    },
  },
}
