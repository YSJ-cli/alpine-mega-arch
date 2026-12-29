Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$as=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} | Select-Object -First 1
function Read-AwaitedItem($s,$t){$task=$as.MakeGenericMethod($t).Invoke($null,@($s)); $task.Wait(); $task.Result}
$l=[Windows.Globalization.Language]::new('zh-CN')
$ocr=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($l)
foreach($f in $args) {
 $file=Read-AwaitedItem ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Resolve-Path -LiteralPath $f).Path)) ([Windows.Storage.StorageFile])
 $st=Read-AwaitedItem ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
 $dec=Read-AwaitedItem ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $bitmap=Read-AwaitedItem ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $res=Read-AwaitedItem ($ocr.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
 $f + ' '+ ($res.Text -replace ' ','')
 $bitmap.Dispose();$st.Dispose()
}
