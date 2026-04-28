@echo off
setlocal

:: Activate the videolingo environment
call conda activate videolingo

:: Create a directory for the wheel files
if not exist wheels mkdir wheels

:: Remove old wheel files
del /Q wheels\*

:: Create a temporary requirements file without demucs
type requirements.txt | findstr /v "./demucs" > temp_requirements.txt

:: Package all dependencies as wheel files, except for demucs
pip wheel --wheel-dir=wheels -r temp_requirements.txt

:: Remove the temporary requirements file
del temp_requirements.txt

:: Create a compressed archive of the wheel files
tar -czvf videolingo_wheels.tar.gz wheels

echo Packaging complete. The wheel files are in videolingo_wheels.tar.gz
echo Note: demucs will be installed from the local directory during the setup process.

endlocal
