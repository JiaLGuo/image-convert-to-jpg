@echo off
chcp 65001 >nul
title 圖片轉 JPG - 安裝依賴並執行

cd /d "%~dp0"
set "VENV_DIR=.venv"

echo ========================================
echo   圖片轉 JPG - 一鍵安裝依賴並執行
echo   （使用虛擬環境）
echo ========================================
echo.

if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [1/3] 建立虛擬環境...
    python -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo 建立虛擬環境失敗，請確認已安裝 Python 並加入 PATH。
        pause
        exit /b 1
    )
    echo 虛擬環境已建立。
) else (
    echo [1/3] 使用既有虛擬環境 %VENV_DIR%
)
echo.

echo [2/3] 啟動虛擬環境並安裝依賴...
call "%VENV_DIR%\Scripts\activate.bat"
pip install -r requirements.txt -q
if errorlevel 1 (
    echo 依賴安裝失敗。
    pause
    exit /b 1
)
echo 依賴就緒。
echo.

echo [3/3] 啟動程式...
echo 無參數時會開啟圖形介面（GUI）；可將資料夾或檔案拖到本 bat 上以用指令列轉換。
echo ----------------------------------------
python convert_to_jpg.py %*
echo ----------------------------------------
echo.
pause
