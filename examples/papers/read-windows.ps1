# Optional adapter for Windows PowerShell 5.1 with English (US) OCR installed.
# Emits JSON to stdout. Reads only the six PNGs next to this script.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name.StartsWith('IAsyncOperation')
} | Select-Object -First 1

function Get-PaperOperation($Operation, [type]$ResultType) {
    $task = $asTask.MakeGenericMethod($ResultType).Invoke($null, @($Operation))
    return $task.GetAwaiter().GetResult()
}

function Read-PaperText([string]$FileName) {
    $source = $canvas = $graphics = $memory = $stream = $pixels = $null
    try {
        $source = [Drawing.Bitmap]::new($FileName)
        $canvas = [Drawing.Bitmap]::new($source.Width * 2 + 64, $source.Height * 2 + 64)
        $graphics = [Drawing.Graphics]::FromImage($canvas)
        $graphics.Clear([Drawing.Color]::White)
        $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $graphics.DrawImage($source, 32, 32, ($source.Width * 2), ($source.Height * 2))
        $memory = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
        $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForWrite($memory)
        $canvas.Save($stream, [Drawing.Imaging.ImageFormat]::Png)
        $stream.Flush()
        $memory.Seek(0)
        $decoder = Get-PaperOperation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($memory)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $pixels = Get-PaperOperation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $result = Get-PaperOperation ($engine.RecognizeAsync($pixels)) ([Windows.Media.Ocr.OcrResult])
        return $result.Text
    } finally {
        foreach ($resource in @($pixels, $stream, $memory, $graphics, $canvas, $source)) {
            if ($null -ne $resource) { $resource.Dispose() }
        }
    }
}

$language = [Windows.Globalization.Language]::new('en-US')
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
if (!$engine) { throw 'Windows English (US) OCR is unavailable.' }
$rows = foreach ($topic in 'birds', 'forest', 'water') {
    foreach ($dpi in 144, 72) {
        $file = "$topic-$dpi.png"
        [pscustomobject]@{name=$file; raw=(Read-PaperText (Join-Path $PSScriptRoot $file))}
    }
}
$rows | ConvertTo-Json
