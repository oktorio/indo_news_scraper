\
@echo off
setlocal
cd /d %~dp0
echo [SETUP] Membuat virtualenv (jika belum)...
if not exist .venv (
  py -m venv .venv
  call .venv\Scripts\pip install --upgrade pip
)
echo [INSTALL] Menginstall dependencies...
call .venv\Scripts\pip install -r requirements.txt
echo [RUN] Menjalankan sekali...
call .venv\Scripts\python main.py --once
echo.
echo Selesai. Tekan tombol apa saja untuk menutup jendela...
pause >nul
