@echo off
setlocal

:: Quick CLI launcher - assumes setup already done
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)

python -c "from furdown.cli.commands import main; import sys; sys.exit(main())" %*

endlocal
