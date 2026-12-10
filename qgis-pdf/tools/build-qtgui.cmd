@echo off
rem Usage: build-qtgui.cmd <builddir-name>   (e.g. build-ctrl, build-fix)
rem Configures qtbase (OSGeo4W qt6 6.11.3-1 compatible flags) and builds only the Gui target.
setlocal
set ROOT=%~dp0
set ROOT=%ROOT:~0,-1%
set BDIR=%ROOT%\%1
set SRC=%ROOT%\%2
if "%2"=="" set SRC=%ROOT%\qtbase
set O4W=%ROOT%\deps\o4w
set CMAKEDIR=%APPDATA%\Python\Python311\Scripts
set NINJADIR=%LOCALAPPDATA%\Programs\Python\Python311\Scripts

call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" -vcvars_ver=14.44 || exit /b 1
set PATH=%CMAKEDIR%;%NINJADIR%;%O4W%\bin;%PATH%
set INCLUDE=%O4W%\include;%INCLUDE%
set LIB=%O4W%\lib;%LIB%
set CMAKE_INCLUDE_PATH=%O4W:\=/%/include
set CMAKE_LIBRARY_PATH=%O4W:\=/%/lib

if not exist "%BDIR%" mkdir "%BDIR%"
cd /d "%BDIR%" || exit /b 1

if not exist build.ninja (
  call "%SRC%\configure.bat" -prefix "%BDIR%\install" -release -force-debug-info ^
    -nomake tests -nomake examples ^
    -system-libpng -system-libjpeg -system-zlib -system-freetype -qt-sqlite ^
    -- -DCMAKE_PREFIX_PATH=%O4W:\=/% || exit /b 1
)
cmake --build . --target Gui --parallel || exit /b 1
echo BUILD-OK
