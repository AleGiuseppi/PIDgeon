@echo off
setlocal
cd /d "%~dp0"

rem Interprete: preferisce il launcher "py -3", altrimenti "python" dal PATH.
set "PY=py -3"
py -3 -c "import sys" >nul 2>&1 || set "PY=python"
%PY% -c "import sys" >nul 2>&1 || goto :nopython

rem Dipendenze: installate solo se mancano.
%PY% -c "import PySide6, pyqtgraph, numpy" >nul 2>&1
if errorlevel 1 (
    echo Prima esecuzione: installo le dipendenze ^(PySide6, pyqtgraph, numpy^)...
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 goto :errore
)

%PY% -m pidgeon
if errorlevel 1 goto :errore
exit /b 0

:nopython
echo.
echo Python non trovato. Installalo da python.org spuntando "Add python.exe to PATH".
pause
exit /b 1

:errore
echo.
echo Avvio fallito: leggi il messaggio di errore qui sopra.
pause
exit /b 1
