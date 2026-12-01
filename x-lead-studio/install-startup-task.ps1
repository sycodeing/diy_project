$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $ProjectRoot ".venv\Scripts\pythonw.exe"
$Launcher = Join-Path $ProjectRoot "run-background.pyw"
$LegacyRunScript = Join-Path $ProjectRoot "run.ps1"
$RunKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$RunName = "DiyProjectXLeadStudio"
$Command = "`"$Python`" `"$Launcher`""

foreach ($RequiredPath in @($Python, $Launcher)) {
  if (-not (Test-Path -LiteralPath $RequiredPath -PathType Leaf)) {
    throw "Required startup file is missing: $RequiredPath"
  }
}

# Keep this installer filename compatible with existing setup instructions.
# Direct pythonw startup never creates a PowerShell or console window.
$ExistingValue = (Get-ItemProperty -LiteralPath $RunKey -Name $RunName -ErrorAction SilentlyContinue).$RunName
if ($ExistingValue -and $ExistingValue -ne $Command -and -not $ExistingValue.Contains($LegacyRunScript)) {
  throw "The existing $RunName startup entry belongs to a different launcher; inspect it before replacing it."
}
$LegacyTask = Get-ScheduledTask -TaskName "DIY X Lead Studio" -ErrorAction SilentlyContinue
if ($LegacyTask) {
  $Actions = @($LegacyTask.Actions)
  if ($Actions.Count -ne 1 -or $Actions[0].Arguments -notlike "*$LegacyRunScript*") {
    throw "The existing scheduled task uses a different launcher; inspect it before replacing it."
  }
}

if (-not (Test-Path -LiteralPath $RunKey)) {
  New-Item -Path $RunKey | Out-Null
}
New-ItemProperty -LiteralPath $RunKey -Name $RunName -Value $Command -PropertyType String -Force | Out-Null
$InstalledValue = (Get-ItemProperty -LiteralPath $RunKey -Name $RunName).$RunName
if ($InstalledValue -cne $Command) {
  throw "The startup entry could not be verified; the legacy task was preserved."
}
if ($LegacyTask) {
  Unregister-ScheduledTask -InputObject $LegacyTask -Confirm:$false
}
Write-Output "Installed current-user login startup: $Command"
Write-Output "Logs: $(Join-Path $ProjectRoot '.data\logs\studio.log')"
