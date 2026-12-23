@echo off
cd /d "%~dp0"
echo Menjalankan Web Pembagian Tugas & Perutean Teknisi di http://127.0.0.1:8000 ...
echo Jangan tutup jendela ini selama aplikasi web sedang dipakai.
start "" http://127.0.0.1:8000
python -m uvicorn main:app --host 127.0.0.1 --port 8000
pause
