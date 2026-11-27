<#
  Builds the two submission artifacts:
    1. confdb_dump.sql                       (pg_dump of the schema, seed data and view)
    2. Assignment-3_Last1_Last2_Last3.zip    (everything Moodle needs, next to this folder)

  Before running:
    * run  python setup_db.py   so the database holds the ORIGINAL seed data
    * fill in executive_summary.md and links.txt
    * set the password for this window:   $env:PGPASSWORD = "your postgres password"

  Usage:
    .\build_submission.ps1 -LastNames Abishev          (one member)
    .\build_submission.ps1 -LastNames Abishev,Ivanov   (group)
    .\build_submission.ps1 -LastNames Abishev,Ivanov -SkipDump   (rebuild the ZIP, keep the existing dump)
#>
param(
    [Parameter(Mandatory = $true)][string[]]$LastNames,
    [string]$DbName = "confdb",
    [string]$DbUser = "postgres",
    [string]$DbHost = "localhost",
    [int]$DbPort = 5432,
    [switch]$SkipDump
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. SQL export (-SkipDump keeps the existing confdb_dump.sql, no password needed)
$dump = Join-Path $root "confdb_dump.sql"
if ($SkipDump) {
    if (-not (Test-Path $dump)) { throw "confdb_dump.sql does not exist yet. Run without -SkipDump first." }
    Write-Host "Keeping the existing $dump"
} else {
    if (-not $env:PGPASSWORD) { throw 'Set the password first:  $env:PGPASSWORD = "your password"' }
    $pgDump = "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
    if (-not (Test-Path $pgDump)) { $pgDump = (Get-Command pg_dump -ErrorAction Stop).Source }
    $raw = Join-Path $env:TEMP "confdb_dump_raw.sql"
    & $pgDump -h $DbHost -p $DbPort -U $DbUser -d $DbName --no-owner --no-privileges --encoding=UTF8 -f $raw
    if ($LASTEXITCODE -ne 0) { throw "pg_dump failed (exit code $LASTEXITCODE)" }
    # Newer pg_dump versions add psql-only \restrict / \unrestrict lines; remove them so the file is plain SQL.
    $lines = Get-Content -LiteralPath $raw -Encoding UTF8 | Where-Object { $_ -notmatch '^\\(un)?restrict\b' }
    # Write with LF endings and no BOM: CRLF would corrupt the COPY data blocks when restoring.
    [System.IO.File]::WriteAllText($dump, (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
    Remove-Item $raw
    Write-Host "Wrote $dump"
}
if (-not (Select-String -LiteralPath $dump -Pattern "CREATE VIEW public.accepted_paper_schedule" -Quiet)) {
    throw "The dump does not contain the view accepted_paper_schedule. Run python setup_db.py first."
}

# 2. refuse to zip unfinished paperwork
foreach ($f in "executive_summary.md", "links.txt") {
    if (Select-String -LiteralPath (Join-Path $root $f) -Pattern "\[FILL IN" -Quiet) {
        throw "$f still contains [FILL IN] placeholders. Complete it, then run this script again."
    }
}

# 3. ZIP
$zip = Join-Path (Split-Path $root -Parent) ("Assignment-3_" + ($LastNames -join "_") + ".zip")
$stage = Join-Path $env:TEMP "assignment3_stage"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
robocopy $root $stage /E /XD .venv venv __pycache__ .git /XF *.zip *.pyc video_script.md /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed (exit code $LASTEXITCODE)" }
if (Test-Path $zip) { Remove-Item $zip -Force }
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
# Entry names must use "/" (CreateFromDirectory writes "\" on Windows PowerShell 5.1, which Mac/Linux unzip tools mishandle)
$stream = [System.IO.File]::Open($zip, [System.IO.FileMode]::Create)
$archive = New-Object System.IO.Compression.ZipArchive($stream, [System.IO.Compression.ZipArchiveMode]::Create)
Get-ChildItem $stage -Recurse -File | ForEach-Object {
    $name = $_.FullName.Substring($stage.Length + 1).Replace("\", "/")
    [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $_.FullName, $name)
}
$archive.Dispose()
$stream.Dispose()
Remove-Item $stage -Recurse -Force
Write-Host "Wrote $zip"
Write-Host "Reminder: the video is NOT part of the ZIP; only its link (in links.txt) is."
