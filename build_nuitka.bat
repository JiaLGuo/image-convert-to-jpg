@echo off
REM 使用 Nuitka 打包成單一 exe（建議：體積小、效能佳）
REM 需先：pip install nuitka pillow pillow-heif

python -m nuitka --standalone --onefile --output-dir=dist --output-filename=convert_to_jpg.exe --include-module=color_utils --include-module=path_utils --include-module=PIL.ImageCms convert_to_jpg.py
echo 完成後執行檔在 dist\convert_to_jpg.exe
