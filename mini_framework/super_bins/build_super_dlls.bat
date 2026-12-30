@echo off
setlocal enabledelayedexpansion

echo ======================================================
echo    MINI_FRAMEWORK - Native C++ DLL Auto-Builder
echo ======================================================

set "SUPER_DIR=%~dp0"
if "%SUPER_DIR:~-1%"=="\" set "SUPER_DIR=%SUPER_DIR:~0,-1%"
for %%I in ("%SUPER_DIR%\..") do set "MF_DIR=%%~fI"
for %%I in ("%MF_DIR%\..") do set "ROOT_DIR=%%~fI"

set "SRC_DIR=%SUPER_DIR%\source"
set "OUT_DIR=%SUPER_DIR%\windows"
set "GXX=g++"

where %GXX% >nul 2>nul
if %ERRORLEVEL% neq 0 (
    if exist "C:\ProgramData\mingw64\mingw64\bin\g++.exe" (
        set "GXX=C:\ProgramData\mingw64\mingw64\bin\g++.exe"
    ) else if exist "C:\mingw64\bin\g++.exe" (
        set "GXX=C:\mingw64\bin\g++.exe"
    ) else (
        echo [ERROR] g++ compiler not found in PATH or standard MinGW directories.
        exit /b 1
    )
)

if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"

echo Using compiler: %GXX%
echo Source folder:   mini_framework\super_bins\source\
echo Output folder:   mini_framework\super_bins\windows\
echo.

set "TARGET=%~1"
set "FAILURES=0"
set "COUNT=0"

if not "%TARGET%"=="" (
    call :BUILD_ONE "%TARGET%"
    goto :AFTER_BUILD
)

for %%F in ("%SRC_DIR%\*.cpp") do (
    call :BUILD_ONE "%%~nF"
)

:AFTER_BUILD
echo.
if %FAILURES% gtr 0 (
    echo [ERROR] %FAILURES% super library/libraries failed to compile.
    exit /b %FAILURES%
) else (
    echo [OK] Built %COUNT% super library/libraries successfully.
)

echo.
echo Running mini_framework Python ctypes smoke test...
pushd "%ROOT_DIR%"
python -c "from mini_framework.helpers.super_binder import load_super_libs; libs = load_super_libs(strict=True); print('[SUCCESS] All super_bins C++ DLLs loaded cleanly!')"
set "TEST_EXIT=%ERRORLEVEL%"
popd
if %TEST_EXIT% neq 0 (
    echo [WARNING] super_binder encountered errors. Check function signatures.
    exit /b %TEST_EXIT%
)

echo.
echo ======================================================
echo    All mini_framework super binaries up to date!
echo ======================================================
exit /b 0

:BUILD_ONE
set "LIBNAME=%~1"
set "SRC=%SRC_DIR%\%LIBNAME%.cpp"
set "OUT=%OUT_DIR%\%LIBNAME%.dll"

if not exist "%SRC%" (
    echo [SKIP] Source file not found: mini_framework\super_bins\source\%LIBNAME%.cpp
    exit /b 0
)

set /a COUNT+=1
echo [BUILDING] mini_framework\super_bins\source\%LIBNAME%.cpp -^> mini_framework\super_bins\windows\%LIBNAME%.dll ...
"%GXX%" -O3 -shared -std=c++17 -static -o "%OUT%" "%SRC%"
if %ERRORLEVEL% neq 0 (
    echo [FAILED] Failed to compile mini_framework\super_bins\source\%LIBNAME%.cpp
    set /a FAILURES+=1
) else (
    echo [SUCCESS] mini_framework\super_bins\windows\%LIBNAME%.dll built successfully.
)
exit /b 0