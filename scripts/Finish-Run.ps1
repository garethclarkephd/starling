<#
.SYNOPSIS
    Runs grade, export-session, collect, and analyse for a completed Starling Track A run.
.DESCRIPTION
    Optionally brings this checkout up to date with origin/main (refusing to merge on a dirty
    or diverged tree), then invokes scripts/run_experiment.py finish in one repeatable command.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$RunId,

    [Parameter(Mandatory = $true)]
    [string]$Repo,

    [string]$Experiment = "experiments/E-001-concurrency-sweep",

    [string[]]$Transcript = @(),

    [string]$AgentId = "",

    [switch]$WriteResults,

    [switch]$SkipGrade,

    [switch]$NoSync
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

if (-not $NoSync) {
    $dirty = git -C $RepoRoot status --porcelain
    if ($LASTEXITCODE -ne 0) {
        Write-Error "git status failed in $RepoRoot"
        exit 1
    }
    if ($dirty) {
        Write-Warning "Working tree in $RepoRoot is dirty; commit or stash changes or pass -NoSync."
        exit 1
    }
    git -C $RepoRoot fetch --quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "git fetch failed; check network or pass -NoSync."
        exit 1
    }
    $behind = git -C $RepoRoot rev-list --count "HEAD..@{u}" 2>$null
    $ahead = git -C $RepoRoot rev-list --count "@{u}..HEAD" 2>$null
    if ($LASTEXITCODE -eq 0) {
        if ([int]$behind -gt 0 -and [int]$ahead -gt 0) {
            Write-Warning "Branch has diverged from upstream (ahead $ahead, behind $behind); refusing to merge."
            exit 1
        }
        if ([int]$behind -gt 0) {
            git -C $RepoRoot pull --ff-only
            if ($LASTEXITCODE -ne 0) {
                Write-Error "git pull --ff-only failed."
                exit 1
            }
        }
    }
}

$pyArgs = @(
    (Join-Path $RepoRoot "scripts\run_experiment.py"),
    "finish",
    "--experiment", $Experiment,
    "--run-id", $RunId,
    "--repo", $Repo
)

if ($Transcript.Count -gt 0) {
    $pyArgs += "--transcript"
    $pyArgs += $Transcript
}
if ($AgentId) {
    $pyArgs += @("--agent-id", $AgentId)
}
if ($SkipGrade) {
    $pyArgs += "--skip-grade"
}
if ($WriteResults) {
    $pyArgs += "--write-results"
}

& py @pyArgs
exit $LASTEXITCODE
