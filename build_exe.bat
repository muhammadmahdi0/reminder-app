@echo off
REM Light Alarm - exe + installer বানানোর স্ক্রিপ্ট (Windows)
REM প্রথমে একবার: pip install pyinstaller pystray pillow
REM ইনস্টলার বানাতে Inno Setup লাগবে: https://jrsoftware.org/isdl.php
pip install pyinstaller pystray pillow
pyinstaller --onefile --windowed --name LightAlarm --icon icon.ico --add-data "icon.ico;." alarm.py
echo.
echo exe হয়ে গেছে: dist\LightAlarm.exe
echo.
where ISCC >nul 2>nul
if %errorlevel%==0 (
  echo Inno Setup পাওয়া গেছে — ইনস্টলার বানানো হচ্ছে...
  ISCC installer.iss
  echo.
  echo ইনস্টলার হয়ে গেছে: dist-installer\LightAlarm-Setup.exe
) else (
  echo Inno Setup পাওয়া যায়নি — শুধু exe বানানো হয়েছে।
  echo ইনস্টলার বানাতে https://jrsoftware.org/isdl.php থেকে Inno Setup ইনস্টল করে আবার চালান।
)
pause
