@echo off
setlocal enabledelayedexpansion

for %%I in ("%~dp0..") do set "REPO_ROOT=%%~fI"
if not defined GMX_ROOT_DIR set "GMX_ROOT_DIR=%REPO_ROOT%\gromacs"
if not defined GMX_SOURCE set "GMX_SOURCE=%GMX_ROOT_DIR%\gromacs-2026.3"
if not defined GMX_BUILD set "GMX_BUILD=%GMX_ROOT_DIR%\build-2026.3-AVX512-CUDA-PLUMED-sm120"
if not defined GMX_INSTALL set "GMX_INSTALL=%GMX_ROOT_DIR%\gromacs-2026.3-AVX512-CUDA-PLUMED-sm120"
if not defined GMX_CUDA_ARCH set "GMX_CUDA_ARCH=89;90;120"
if not defined CMAKE_EXE set "CMAKE_EXE=cmake"
if not defined NINJA_EXE set "NINJA_EXE=ninja"

if not defined VS_VCVARS (
    echo [ERROR] Please set VS_VCVARS to the path of vcvars64.bat before running this script.
    exit /b 1
)
if not defined CUDA_PATH (
    echo [ERROR] Please set CUDA_PATH to your installed CUDA Toolkit directory.
    exit /b 1
)

echo [1/5] Setting Visual Studio environment...
call "%VS_VCVARS%"
if errorlevel 1 exit /b %errorlevel%

echo [2/5] Setting CUDA environment...
set "PATH=%REPO_ROOT%\miniconda3\Library\bin;%CUDA_PATH%\bin;%PATH%"
set "LIB=%REPO_ROOT%;%CUDA_PATH%\lib\x64;%LIB%"
set "INCLUDE=%CUDA_PATH%\include;%INCLUDE%"

if exist "%GMX_BUILD%" rmdir /s /q "%GMX_BUILD%"
mkdir "%GMX_BUILD%"
cd /d "%GMX_BUILD%"

echo [3/5] CMake Configuration...
"%CMAKE_EXE%" ^
  "%GMX_SOURCE%" ^
  -G "Ninja" ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DGMX_SIMD=AVX_512 ^
  -DGMX_GPU=CUDA ^
  -DCMAKE_CUDA_ARCHITECTURES="%GMX_CUDA_ARCH%" ^
  -DGMX_FFT_LIBRARY=fftpack ^
  -DGMX_BUILD_SHARED_LIBS=OFF ^
  -DGMX_MPI=OFF ^
  -DGMX_OPENMP=ON ^
  -DGMX_HWLOC=OFF ^
  -DGMX_USE_PLUMED=ON ^
  -DCMAKE_C_FLAGS_RELEASE="/arch:AVX512" ^
  -DCMAKE_CXX_FLAGS_RELEASE="/arch:AVX512" ^
  -DCMAKE_INSTALL_PREFIX="%GMX_INSTALL%"
if errorlevel 1 exit /b %errorlevel%

echo [4/5] Building and installing...
"%NINJA_EXE%" -j 8
if errorlevel 1 exit /b %errorlevel%
"%NINJA_EXE%" install
if errorlevel 1 exit /b %errorlevel%

echo [5/5] Copying runtime DLLs...
if exist "%CUDA_PATH%\bin\x64" (
    xcopy /Y "%CUDA_PATH%\bin\x64\*.dll" "%GMX_INSTALL%\bin\"
) else (
    xcopy /Y "%CUDA_PATH%\bin\*.dll" "%GMX_INSTALL%\bin\"
)

if defined PLUMED_DLL_DIR (
    if exist "%PLUMED_DLL_DIR%" (
        xcopy /Y "%PLUMED_DLL_DIR%\*.dll" "%GMX_INSTALL%\bin\"
    )
) else (
    echo [NOTE] PLUMED_DLL_DIR not set; copy libplumedKernel.dll and dependencies into %GMX_INSTALL%\bin\ if dynamically linked.
)

echo Done: %GMX_INSTALL%
"%GMX_INSTALL%\bin\gmx.exe" --version
