$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$GmxExe = if ($env:GMX_EXE) { $env:GMX_EXE } else { Join-Path $RepoRoot "gromacs\gromacs-2026.3-AVX512-CUDA-sm120\bin\gmx.exe" }
Set-Location (Join-Path $RepoRoot "test\test_water_system")

Write-Host "=== Testing gromacs-2026.3-AVX512-CUDA-sm120 (CPU only) ==="
& $GmxExe mdrun -s em_test2.tpr -deffnm em_test2_cpu -nt 4
if ($LASTEXITCODE -ne 0) { Write-Host "mdrun CPU FAILED"; exit }
Write-Host "mdrun CPU SUCCESS"

Write-Host ""
Write-Host "=== Testing gromacs-2026.3-AVX512-CUDA-sm120 (GPU) ==="
& $GmxExe mdrun -s em_test2.tpr -deffnm em_test2_gpu -nt 4 -gpu_id 0 -nb gpu -pme cpu
if ($LASTEXITCODE -ne 0) { Write-Host "mdrun GPU FAILED"; exit }
Write-Host "mdrun GPU SUCCESS"

Write-Host ""
Write-Host "=== TEST COMPLETED ==="
