$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name.StartsWith('IAsyncOperation')
} | Select-Object -First 1
function Wait-OcrResult($operation, [type]$type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    $task.GetAwaiter().GetResult()
}
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))
if(!$engine){throw 'English OCR missing'}
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
while ($null -ne ($encoded = [Console]::ReadLine())) {
    $details = $encoded.StartsWith("words:")
    if ($details) { $encoded = $encoded.Substring(6) }
    $memory = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $stream = $null
    $pixels = $null
    try {
        $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForWrite($memory)
        $bytes = [Convert]::FromBase64String($encoded)
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush()
        $memory.Seek(0)
        $decoder = Wait-OcrResult ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($memory)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $pixels = Wait-OcrResult ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        if ([Math]::Max($pixels.PixelWidth, $pixels.PixelHeight) -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension) {
            throw "Image exceeds Windows OCR dimension limit"
        }
        $ocr = Wait-OcrResult ($engine.RecognizeAsync($pixels)) ([Windows.Media.Ocr.OcrResult])
        $lines = @(foreach ($line in $ocr.Lines) {
            if ([string]::IsNullOrWhiteSpace($line.Text)) { continue }
            $left = $top = 1e6
            $right = $bottom = 0.0
            if ($details) { $tokens = [Collections.Generic.List[object]]::new() }
            foreach ($word in $line.Words) {
                $r = $word.BoundingRect
                if ($details -and ![string]::IsNullOrWhiteSpace($word.Text)) {
                    $tokens.Add(@($word.Text, [int]$r.X, [int]$r.Y, [int]($r.X+$r.Width), [int]($r.Y+$r.Height)))
                }
                $left = [Math]::Min($left, [double]$r.X)
                $top = [Math]::Min($top, [double]$r.Y)
                $right = [Math]::Max($right, [double]($r.X + $r.Width))
                $bottom = [Math]::Max($bottom, [double]($r.Y + $r.Height))
            }
            $row = @{
                text = $line.Text
                box = @([int]$left, [int]$top, [int]$right, [int]$bottom)
                score = $null
            }
            if ($details) { $row.words = $tokens.ToArray() }
            [PSCustomObject]$row
        })
        [Console]::WriteLine((ConvertTo-Json -InputObject $lines -Depth 5 -Compress))
    } finally {
        if ($null -ne $pixels) { $pixels.Dispose() }
        if ($null -ne $stream) { $stream.Dispose() }
        $memory.Dispose()
    }
}
