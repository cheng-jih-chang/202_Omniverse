@echo off
setlocal EnableExtensions

set "LAUNCHER_ROOT=%~dp0"
set "PROJECT_ROOT=%LAUNCHER_ROOT%kit-app-template"
set "REPO_BAT=%PROJECT_ROOT%\repo.bat"
set "KIT_EXE=%PROJECT_ROOT%\_build\windows-x86_64\release\kit\kit.exe"
set "APP_CONFIG=%PROJECT_ROOT%\_build\windows-x86_64\release\apps\my_company.my_usd_composer.kit"
set "SOURCE_APP=%PROJECT_ROOT%\source\apps\my_company.my_usd_composer.kit"
set "PM_PACKAGES_ROOT=%LOCALAPPDATA%\NVIDIA\packman-repo"
set "MODE=launch"

if /I "%~1"=="--verify-only" set "MODE=verify"
if /I "%~1"=="--build-only" set "MODE=build"

echo ============================================================
echo My USD Composer
echo ============================================================
echo Project root:
echo %PROJECT_ROOT%
echo.
echo Kit executable:
echo %KIT_EXE%
echo.
echo Application configuration:
echo %APP_CONFIG%
echo.

if not exist "%PROJECT_ROOT%\" (
    echo ERROR: Kit App Template directory was not found.
    echo Expected:
    echo %PROJECT_ROOT%
    goto :FAILED
)

if not exist "%REPO_BAT%" (
    echo ERROR: repo.bat was not found.
    echo Expected:
    echo %REPO_BAT%
    goto :FAILED
)

if /I "%MODE%"=="verify" goto :VERIFY_ARTIFACTS
if /I "%MODE%"=="build" goto :BUILD

if not exist "%KIT_EXE%" goto :BUILD
if not exist "%APP_CONFIG%" goto :BUILD

goto :LAUNCH

:BUILD
echo Build is required.
echo.

if not exist "%SOURCE_APP%" (
    echo ERROR: Source application configuration was not found.
    echo Expected:
    echo %SOURCE_APP%
    echo.
    echo Stop here. Do not rename another application or modify repo.toml.
    goto :FAILED
)

pushd "%PROJECT_ROOT%"
call "%REPO_BAT%" build
set "BUILD_EXIT_CODE=%ERRORLEVEL%"
popd

if not "%BUILD_EXIT_CODE%"=="0" (
    echo.
    echo ERROR: Build failed with exit code %BUILD_EXIT_CODE%.
    goto :FAILED
)

:VERIFY_ARTIFACTS
if not exist "%KIT_EXE%" (
    echo ERROR: kit.exe is missing.
    echo Expected:
    echo %KIT_EXE%
    goto :FAILED
)

if not exist "%APP_CONFIG%" (
    echo ERROR: Built application configuration is missing.
    echo Expected:
    echo %APP_CONFIG%
    echo.
    echo Stop here. Do not copy or rename a different .kit file.
    goto :FAILED
)

echo Verification passed.
echo Kit executable and application configuration both exist.
echo.

if /I "%MODE%"=="verify" exit /b 0
if /I "%MODE%"=="build" exit /b 0

:LAUNCH
echo Starting My USD Composer...
echo.

pushd "%PROJECT_ROOT%"
"%KIT_EXE%" "%APP_CONFIG%"
set "APP_EXIT_CODE=%ERRORLEVEL%"
popd

if not "%APP_EXIT_CODE%"=="0" (
    echo.
    echo ERROR: My USD Composer exited with code %APP_EXIT_CODE%.
    goto :FAILED
)

exit /b 0

:FAILED
echo.
echo Startup failed.
pause
exit /b 1
