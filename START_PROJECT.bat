@echo off
echo ========================================
echo  Crop Disease Detection - Starting
echo ========================================
echo.

cd /d "d:\projects\crop"

echo Activating virtual environment...
call venv\Scripts\activate.bat

echo.
echo Starting Flask server...
echo.
echo Server will be available at: http://localhost:5000
echo Press Ctrl+C to stop the server
echo ========================================
echo.

python app.py

pause


