param([switch]$Run)
$ErrorActionPreference = 'Stop'
$Candidate = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_final_review_corrections_20261125'
$Workspace = 'D:\2111\future_work\lrsc_operator_output_v3\p10_m4_real_evaluation_20261125'
$Command = "& '$Candidate\RUN_M4_STAGED.ps1' -Receipt '$Workspace\P10_M4_EVALUATION_RECEIPT.json' -StageRoot '$Workspace' -OutputParent '$Workspace'"
if (-not $Run) {
  Write-Output 'Reproduction invocation (not run):'
  Write-Output $Command
  Write-Output 'Use -Run only to start a new full M4 execution; the completed evidence already exists.'
  exit 0
}
Invoke-Expression $Command
