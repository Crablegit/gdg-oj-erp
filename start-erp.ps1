$ErrorActionPreference = 'Stop'
$python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
$manage = Join-Path $PSScriptRoot 'erp\manage.py'
$packages = Join-Path $PSScriptRoot '.local\erp-packages'
$needsPillow = -not (Test-Path (Join-Path $packages 'PIL\__init__.py'))
if ($needsPillow) {
    & $python -c "import importlib.util, sys; sys.exit(importlib.util.find_spec('PIL') is None)"
    $needsPillow = $LASTEXITCODE -ne 0
}
$missing = @('django', 'waitress', 'psycopg') | Where-Object { -not (Test-Path (Join-Path $packages "$_\__init__.py")) }
if ($needsPillow -or $missing) {
    & $python -m pip install --target $packages -r (Join-Path $PSScriptRoot 'erp\requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Không thể cài thư viện ERP.' }
}
& $python $manage localerp
exit $LASTEXITCODE
