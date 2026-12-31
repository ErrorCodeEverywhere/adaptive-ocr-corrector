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
$language=[Windows.Globalization.Language]::new('en-US')
$engines=@([Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language))
if(!$engines[0]){throw 'English OCR missing'}
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
while ($null -ne ($encoded = [Console]::ReadLine())) {
    $multi = $encoded.StartsWith("views:")
    $details = $multi -or $encoded.StartsWith("words:")
    if ($details) { $encoded = $encoded.Substring(6) }
    $images = $encoded.Split(',')
    if ($images.Length -gt 5 -or (!$multi -and $images.Length -ne 1)) { throw 'Invalid image count' }
    $jobs = [Collections.Generic.List[object]]::new()
    $results = [Collections.Generic.List[object]]::new()
    try {
        # Start independent operations before awaiting them, then consume in
        # request order. Each slot reuses its own Windows English OCR engine.
        for ($i=0;$i -lt $images.Length;$i++) {
            if ($engines.Length -le $i) {
                $engines += [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
            }
            $memory = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
            $stream = $null
            try {
                $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForWrite($memory)
                $bytes = [Convert]::FromBase64String($images[$i])
                $stream.Write($bytes, 0, $bytes.Length)
                $stream.Flush()
                $memory.Seek(0)
                $decoder = Wait-OcrResult ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($memory)) ([Windows.Graphics.Imaging.BitmapDecoder])
                $pixels = Wait-OcrResult ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
                $job = @{pixels=$pixels; task=$null}
                $jobs.Add($job)
                if ([Math]::Max($pixels.PixelWidth, $pixels.PixelHeight) -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension) {
                    throw "Image exceeds Windows OCR dimension limit"
                }
                $op = $engines[$i].RecognizeAsync($pixels)
                $job.task = $asTask.MakeGenericMethod([Windows.Media.Ocr.OcrResult]).Invoke($null, @($op))
            } finally {
                if ($null -ne $stream) { $stream.Dispose() }
                $memory.Dispose()
            }
        }
        foreach ($job in $jobs) {
            $ocr = $job.task.GetAwaiter().GetResult()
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
            $results.Add($lines)
        }
        if ($multi) { $answer = $results.ToArray() } else { $answer = $results[0] }
        [Console]::WriteLine((ConvertTo-Json -InputObject $answer -Depth 7 -Compress))
    } finally {
        foreach ($job in $jobs) {
            if ($job.task -and !$job.task.IsCompleted) {
                try { $null = $job.task.GetAwaiter().GetResult() } catch {}
            }
            $job.pixels.Dispose()
        }
    }
}
