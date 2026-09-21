#Requires -Version 5.1
<#
.SYNOPSIS
    Fuzzy-find a markdown file in the repo and serve it in the browser.

.DESCRIPTION
    2-step workflow:
      1. ripgrep finds .md files whose CONTENT matches your search term, you pick one (fzf or menu)
      2. scripts/view-md.py serves the repo at http://localhost:8419/<path> with live
         reload, navigable .md links, and auto-opens your browser

.EXAMPLE
    .\scripts\view-md.ps1 proc_open
    .\scripts\view-md.ps1 "disable_functions"
    .\scripts\view-md.ps1            # no filter: search through all md files
#>
param(
    [Parameter(Position = 0)]
    [string]$Pattern = "",

    [Parameter(Position = 1)]
    [int]$Port = 8419
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    # ---------- Step 1: search file contents with ripgrep ----------
    # -l = list files with matches, -i = case-insensitive, -F = literal (not regex)
    # @() forces an array even for a single match, so $files[0] is a path, not a char
    if ($Pattern -eq "") {
        $files = @(rg --files -g "*.md")
    }
    else {
        $files = @(rg -l -i -F -g "*.md" -- $Pattern .)
    }

    if ($files.Count -eq 0) {
        Write-Host "No markdown files matching '$Pattern'" -ForegroundColor Yellow
        exit 1
    }

    if ($files.Count -eq 1) {
        # Exact single match -> skip the picker
        $choice = $files[0]
    }
    elseif (Get-Command fzf -ErrorAction SilentlyContinue) {
        # ---------- Step 1b: pick with fzf ----------
        $choice = $files | fzf --prompt="md> " --height=40% --layout=reverse
        if (-not $choice) { exit 0 }   # fzf aborted (Esc/Ctrl+C)
    }
    else {
        # ---------- Step 1b: numbered menu fallback ----------
        Write-Host "`nMatching files:" -ForegroundColor Cyan
        for ($i = 0; $i -lt $files.Count; $i++) {
            Write-Host ("  [{0,3}] {1}" -f ($i + 1), $files[$i])
        }
        $sel = Read-Host "`nPick a number (1-$($files.Count)), or q to quit"
        if ($sel -eq "q") { exit 0 }
        $n = 0
        if (-not [int]::TryParse($sel, [ref]$n) -or $n -lt 1 -or $n -gt $files.Count) {
            Write-Host "Invalid selection" -ForegroundColor Red
            exit 1
        }
        $choice = $files[$n - 1]
    }

    # ---------- Step 2: serve with the Python helper (auto-opens browser) ----------
    Write-Host "`nServing: $choice" -ForegroundColor Green
    $py = if (Get-Command python -ErrorAction SilentlyContinue) { "python" }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { "py" }
    else { Write-Host "Python not found on PATH" -ForegroundColor Red; exit 1 }
    & $py (Join-Path $PSScriptRoot "view-md.py") $choice $Port
}
finally {
    Pop-Location
}
