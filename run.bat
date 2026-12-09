@echo off
REM Light Alarm চালানো
python alarm.py
if errorlevel 1 (
  echo.
  echo Python পাওয়া যায়নি। python.org থেকে Python ইনস্টল করুন,
  echo ইনস্টলের সময় "Add Python to PATH"-এ টিক দিতে ভুলবেন না।
  pause
)
