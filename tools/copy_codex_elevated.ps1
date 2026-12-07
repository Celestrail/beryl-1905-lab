$ErrorActionPreference = 'Continue'
$src = 'J:\Users\__USER__\AppData\Local\OpenAI\Codex'
$dst = 'C:\Users\__USER__\AppData\Local\OpenAI\Codex'
robocopy $src $dst /E /COPY:DAT /DCOPY:T /NFL /NDL /R:1 /W:2 /XO /XJD
$exit = $LASTEXITCODE
$codedex = (Get-ChildItem $dst -Recurse -Filter 'codex.exe' -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
$out = "robocopy_exit=$exit codex_exe=$codedex"
Set-Content -Path 'C:\Users\__USER__\codex_copy_result.txt' -Value $out



