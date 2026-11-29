param(
    [string]$VideoPath = 'output\vao_lop.mp4',
    [int[]]$ClosePlayerIds = @(),
    [switch]$CloseOnly
)
$ErrorActionPreference = 'Stop'
foreach ($playerId in $ClosePlayerIds) {
    $openedPlayer = Get-Process -Id $playerId -ErrorAction SilentlyContinue
    if ($openedPlayer -and $openedPlayer.ProcessName -eq 'mpc-hc64') {
        [void]$openedPlayer.CloseMainWindow()
        if (-not $openedPlayer.WaitForExit(3000)) { throw 'Player did not close; output may still be locked.' }
        Write-Output ('Closed diagnostic player: ' + $playerId)
    }
}
if ($CloseOnly) { return }
$videoFullPath = (Resolve-Path -LiteralPath $VideoPath).Path
$playerPath = 'C:\Program Files (x86)\K-Lite Codec Pack\MPC-HC64\mpc-hc64.exe'
Write-Output ('Opening exact path: ' + $videoFullPath)
Get-Item -LiteralPath $videoFullPath | Format-List FullName,Length,Attributes
Get-FileHash -LiteralPath $videoFullPath -Algorithm SHA256 | Format-List
$fileSystem = New-Object -ComObject Scripting.FileSystemObject
Write-Output ('Short path: ' + $fileSystem.GetFile($videoFullPath).ShortPath)
$probePath = 'D:\ffmpeg\bin\ffprobe.exe'
& $probePath -v error -show_entries format=duration,size -of json $videoFullPath
$playerProcess = Start-Process -FilePath $playerPath -ArgumentList @('/new', ('"' + $videoFullPath + '"')) -PassThru
Start-Sleep -Seconds 3
$playerProcess.Refresh()
Write-Output ('Player process: ' + $playerProcess.Id)
Get-CimInstance Win32_Process -Filter ('ProcessId=' + $playerProcess.Id) | Select-Object CommandLine | Format-List
Write-Output ('Window title: ' + $playerProcess.MainWindowTitle)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
if ($playerProcess.MainWindowHandle -ne 0) {
    $playerWindow = [System.Windows.Automation.AutomationElement]::FromHandle($playerProcess.MainWindowHandle)
    $elements = $playerWindow.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
    foreach ($element in $elements) {
        $elementName = $element.Current.Name
        if ($elementName) { Write-Output $elementName }
    }
}
