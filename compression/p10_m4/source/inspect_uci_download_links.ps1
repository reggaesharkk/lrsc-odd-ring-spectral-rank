$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path -Parent $PSScriptRoot
$Output = Join-Path $Root 'P10_M4_UCI_DOWNLOAD_LINKS.json'
$Targets = @(
  [pscustomobject]@{ dataset_id = 791; page_url = 'https://archive.ics.uci.edu/dataset/791/metropt%203%20dataset' },
  [pscustomobject]@{ dataset_id = 447; page_url = 'https://archive.ics.uci.edu/dataset/447/condition%20monitoring%20of%20hydraulic%20systems' }
)
$Results = foreach ($target in $Targets) {
  $response = Invoke-WebRequest -Uri $target.page_url -Method Get -MaximumRedirection 5 -TimeoutSec 30
  $anchorMatches = [regex]::Matches(
    $response.Content,
    '<a\b[^>]*href=["''](?<href>[^"'']+)["''][^>]*>(?<text>.*?)</a>',
    [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor
      [System.Text.RegularExpressions.RegexOptions]::Singleline
  )
  $downloads = foreach ($anchor in $anchorMatches) {
    $label = [System.Net.WebUtility]::HtmlDecode(([regex]::Replace($anchor.Groups['text'].Value, '<[^>]+>', ' '))).Trim()
    if ($label -match '^Download') {
      [pscustomobject]@{
        label = $label
        href = $anchor.Groups['href'].Value
        absolute_url = ([uri]::new([uri]$target.page_url, $anchor.Groups['href'].Value)).AbsoluteUri
      }
    }
  }
  if (@($downloads).Count -ne 1) { throw "Expected one Download link for UCI dataset $($target.dataset_id)." }
  [pscustomobject]@{
    dataset_id = $target.dataset_id
    metadata_page_url = $target.page_url
    metadata_http_status = [int]$response.StatusCode
    download_link = @($downloads)[0]
    archive_requested = $false
    redirect_chain_verified = $false
  }
}
$Evidence = [ordered]@{
  inspection_utc = [DateTime]::UtcNow.ToString('o')
  method = 'HTTP GET of official metadata pages only; parse Download anchor href; no archive request or follow'
  status = 'PASS_METADATA_LINKS_IDENTIFIED'
  datasets = @($Results)
}
$json = $Evidence | ConvertTo-Json -Depth 8
[System.IO.File]::WriteAllText($Output, $json + "`n", [System.Text.UTF8Encoding]::new($false))
Write-Output $json
