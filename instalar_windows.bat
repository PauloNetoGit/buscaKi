@echo off
cd /d "%~dp0"
set "APP=%LOCALAPPDATA%\BuscaKi"
if not exist "%APP%" mkdir "%APP%"
copy /y main.py "%APP%" >nul || goto erro
copy /y buscaki.ico "%APP%" >nul || goto erro
py -m venv "%APP%\venv" || goto erro
"%APP%\venv\Scripts\python.exe" -m pip install customtkinter ddgs requests beautifulsoup4 || goto erro
powershell -NoProfile -Command "$a=Join-Path $env:LOCALAPPDATA 'BuscaKi'; $w=New-Object -ComObject WScript.Shell; foreach($p in 'Desktop','Programs'){$l=$w.CreateShortcut((Join-Path ([Environment]::GetFolderPath($p)) 'BuscaKi.lnk')); $l.TargetPath=Join-Path $a 'venv\Scripts\pythonw.exe'; $l.Arguments=[char]34+(Join-Path $a 'main.py')+[char]34; $l.IconLocation=Join-Path $a 'buscaki.ico'; $l.Save()}" || goto erro
echo Pronto! Abra o BuscaKi pela area de trabalho ou pelo menu Iniciar.
pause
exit /b 0
:erro
echo A instalacao falhou. Confira se o Python esta instalado.
pause
exit /b 1
