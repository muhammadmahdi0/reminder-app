@echo off
REM Light Alarm - exe বানানোর স্ক্রিপ্ট (Windows)
REM প্রথমে একবার: pip install pyinstaller
pyinstaller --onefile --windowed --name LightAlarm alarm.py
echo.
echo হয়ে গেছে! dist\LightAlarm.exe ফাইলটা চালান।
pause
