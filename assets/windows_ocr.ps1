param([string]$ImagePath,[string]$LanguageTag='en-US')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$method=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function AwaitOperation($operation,$resultType) {
 $task=$method.MakeGenericMethod($resultType).Invoke($null,@($operation))
 $task.Wait();$task.Result
}
$file=AwaitOperation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
$stream=AwaitOperation ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
try {
 $decoder=AwaitOperation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $bitmap=AwaitOperation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 try {
  $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($LanguageTag))
  if (!$engine) {throw "OCR language not installed: $LanguageTag. Add its OCR language pack in Windows Settings > Time & language."}
  $result=AwaitOperation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
  $words=@();$lineNumber=0
  foreach($line in $result.Lines) {
   foreach($word in $line.Words) {$r=$word.BoundingRect;$words+=@{text=$word.Text;x=$r.X;y=$r.Y;width=$r.Width;height=$r.Height;line=$lineNumber}}
   $lineNumber++
  }
  $payload=@{text=$result.Text;words=$words;angle=$result.TextAngle}
  [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
  $payload | ConvertTo-Json -Depth 5 -Compress
 } finally {$bitmap.Dispose()}
} finally {$stream.Dispose()}
