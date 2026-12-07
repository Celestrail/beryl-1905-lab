$ErrorActionPreference = 'Continue'
$src = 'J:\Program Files\Tencent\WeType'
$dst = 'C:\Program Files\Tencent\WeType'
New-Item -ItemType Directory -Path 'C:\Program Files\Tencent' -Force | Out-Null
robocopy $src $dst /E /COPY:DAT /DCOPY:T /NFL /NDL /R:1 /W:2 /XO
$exit = $LASTEXITCODE
$files = (Get-ChildItem $dst -Recurse -File -ErrorAction SilentlyContinue).Count
$out = "robocopy_exit=$exit files_copied=$files"
Set-Content -Path 'C:\Users\__USER__\wetype_copy_result.txt' -Value $out

