# 圖片轉 JPG 工具 (Image to JPG Converter)

批次將 PNG、HEIC、WebP、BMP、TIFF、GIF 等格式轉成 JPG，支援圖形介面與指令列，並實作色彩空間、記憶體控管、長路徑與輸出目錄結構保留。

---

## 功能特色

| 項目 | 說明 |
|------|------|
| **多格式** | PNG、HEIC/HEIF、WebP、BMP、TIFF、GIF、JPEG 等。 |
| **色彩空間** | 透過 Pillow `ImageCms` 處理內嵌 ICC Profile（P3、CMYK 等），轉為 sRGB 後存 JPG，提升色彩還原度。 |
| **記憶體控管** | 多進程時 `max_workers` 預設為 `cpu_count - 1`，避免大圖（如航拍）一次吃光記憶體。 |
| **輸出結構** | 指定輸出目錄時，**依來源子資料夾結構**在輸出目錄下建立相同結構（例：`Photos/2024/01/a.png` → `Output/2024/01/a.jpg`）。 |
| **GIF** | 預設只轉第一幀；可選「每一幀存成獨立 JPG」（`檔名_frame_0000.jpg`…）。 |
| **Windows 長路徑** | 使用 `\\?\` 前綴，避免深度巢狀資料夾觸發 MAX_PATH 限制。 |
| **圖形介面** | 無參數執行時開啟 tkinter GUI，可選來源、輸出、品質、遞迴、並行數等。 |
| **一鍵執行** | `安裝並執行.bat` 會建立虛擬環境、安裝依賴並啟動程式（無參數開 GUI）。 |

---

## 環境需求

- **Python** 3.9 或以上  
- 依賴：見 `requirements.txt`（Pillow、pillow-heif）

---

## 快速開始

### 方式一：一鍵安裝並執行（建議，Windows）

1. 雙擊 **`安裝並執行.bat`**
2. 首次會建立虛擬環境（`.venv`）並安裝依賴，接著開啟 **圖形介面**
3. 在 GUI 中「加入檔案」或「加入資料夾」→ 可選「輸出資料夾」→ 按「開始轉換」

若將檔案或資料夾**拖曳到** `安裝並執行.bat` 上，則以指令列模式轉換該路徑。

### 方式二：手動安裝後執行

```bash
# 建立虛擬環境（可選）
python -m venv .venv
.venv\Scripts\activate   # Windows

# 安裝依賴
pip install -r requirements.txt

# 無參數 → 開啟 GUI
python convert_to_jpg.py

# 有參數 → 指令列轉換
python convert_to_jpg.py -o D:\輸出 D:\我的圖片
```

---

## 使用方式

### 圖形介面 (GUI)

- **加入檔案** / **加入資料夾**：選擇要轉換的來源  
- **輸出資料夾**：選填；不選則 JPG 存於來源同目錄；若填寫則**保留子資料夾結構**  
- **JPG 品質**：1–100（預設 92）  
- **遞迴子資料夾**：是否包含子資料夾內的圖片  
- **GIF 每幀存成獨立 JPG**：動畫 GIF 每一幀各存一個 JPG  
- **並行數**：預設為 CPU 核心數 - 1，可自訂  
- **開始轉換**：背景執行，完成後彈窗提示，記錄區顯示明細  

### 指令列 (CLI)

```bash
# 基本：單一檔案
python convert_to_jpg.py photo.png

# 多個路徑（檔案與資料夾可混用）
python convert_to_jpg.py C:\Photos D:\export\a.heic

# 指定輸出目錄（會保留子資料夾結構）
python convert_to_jpg.py -o C:\Output C:\Photos

# 遞迴處理子資料夾
python convert_to_jpg.py -r C:\Photos

# JPG 品質 1–100（預設 92）
python convert_to_jpg.py -q 95 C:\Photos

# 並行數（預設 cpu_count - 1）
python convert_to_jpg.py -j 4 C:\Photos

# GIF 動畫：每一幀存成獨立 JPG
python convert_to_jpg.py --gif-all-frames anim.gif
```

**輸出目錄與子資料夾**：使用 `-o` 時，會依來源路徑的相對結構在輸出目錄下建立對應子資料夾。例如來源為 `D:\Photos\2024\01\a.png`、輸出為 `E:\Out`，則產生 `E:\Out\2024\01\a.jpg`。

---

## 專案結構

```
.
├── convert_to_jpg.py   # 主程式（CLI + GUI、多進程、轉換邏輯）
├── color_utils.py     # ICC / sRGB 色彩轉換（ImageCms）
├── path_utils.py       # Windows 長路徑（\\?\ 前綴）
├── requirements.txt   # 依賴（Pillow、pillow-heif）
├── 安裝並執行.bat      # 一鍵虛擬環境 + 依賴 + 執行（無參數開 GUI）
├── convert_to_jpg.spec # PyInstaller 打包用
├── build_nuitka.bat    # Nuitka 打包腳本
├── .gitignore
├── LICENSE             # 授權（可自訂）
└── README.md           # 本說明
```

---

## 打包成執行檔

### Nuitka（建議：體積小、效能佳）

```bash
pip install nuitka
# 或使用專案內腳本
build_nuitka.bat
```

執行檔會出現在 `dist/convert_to_jpg.exe`。

### PyInstaller

```bash
pip install pyinstaller
pyinstaller convert_to_jpg.spec
```

執行檔在 `dist/convert_to_jpg.exe`。

---

## 上傳到 GitHub

### 1. 在 GitHub 建立新倉庫

- 登入 [GitHub](https://github.com)
- 點 **New repository**
- 填寫倉庫名稱（例如 `image-convert-to-jpg`）、描述、選擇 Public，**不要**勾選「Add a README」（專案已有 README）
- 建立後記下倉庫網址，例如：`https://github.com/你的帳號/image-convert-to-jpg.git`

### 2. 在本機初始化 Git 並推送

在專案目錄（`image_conver_jpg`）開啟終端機，執行：

```bash
# 初始化
git init

# 加入所有檔案（.gitignore 會排除 .venv、dist、__pycache__ 等）
git add .
git commit -m "Initial commit: 圖片轉 JPG 工具（含 GUI、色彩、長路徑、輸出結構）"

# 連到你的 GitHub 倉庫（請替換成你的網址）
git remote add origin https://github.com/你的帳號/image-convert-to-jpg.git

# 推送（主分支名稱依你倉庫設定，常見為 main 或 master）
git branch -M main
git push -u origin main
```

### 3. 之後更新程式再推送

```bash
git add .
git commit -m "說明這次修改內容"
git push
```

---

## 授權

本專案採用 [MIT License](LICENSE)。可自由使用、修改與散布；若需標註作者或年份，請修改 `LICENSE` 中的 `Copyright (c) 2025`。

---

## 依賴與相容

- **Pillow**：讀寫圖片、ICC 色彩轉換（ImageCms）  
- **pillow-heif**：HEIC/HEIF 支援（選用，未安裝則不支援 HEIC）  
- **tkinter**：GUI（通常隨 Python 安裝，無需額外 pip）

若需在 README 中加上「如何取得 Python」或「常見錯誤排除」，可再補一段說明。
