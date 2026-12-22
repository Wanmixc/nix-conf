-- treesitter
vim.g.skip_ts_context_commentstring_module = true

require("ts_context_commentstring").setup({
  enable_autocmd = false,
})

vim.filetype.add({ extension = { wgsl = "wgsl" } })
vim.filetype.add({ extension = { astro = "astro" } })

require("nvim-ts-autotag").setup()

vim.api.nvim_create_autocmd("FileType", {
  callback = function(event)
    local lang = vim.treesitter.language.get_lang(event.match)
    if not lang or not vim.treesitter.language.add(lang) then
      return
    end

    if vim.treesitter.query.get(lang, "highlights") then
      vim.treesitter.start(event.buf, lang)
    end
    if vim.treesitter.query.get(lang, "indents") then
      vim.bo[event.buf].indentexpr = "v:lua.require'nvim-treesitter'.indentexpr()"
    end
  end,
})

local rainbow_delimiters = require("rainbow-delimiters")

vim.g.rainbow_delimiters = {
  strategy = {
    [""] = rainbow_delimiters.strategy["global"],
    vim = rainbow_delimiters.strategy["local"],
  },
  query = {
    [""] = "rainbow-delimiters",
    lua = "rainbow-blocks",
  },
  highlight = {
    "RainbowRed",
    "RainbowYellow",
    "RainbowBlue",
    "RainbowGreen",
    "RainbowViolet",
    "RainbowCyan",
  },
}
