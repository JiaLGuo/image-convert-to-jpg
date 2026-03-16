# convert_to_jpg.py - 批次將圖片轉成 JPG（含色彩、記憶體、路徑、GIF 處理）
r"""
支援格式：PNG、HEIC、WebP、BMP、TIFF 等；GIF 僅處理第一幀（動畫需另寫邏輯）。
- 色彩：透過 ImageCms 處理 P3/CMYK 等 ICC Profile，轉為 sRGB 後存 JPG。
- 記憶體：ProcessPoolExecutor 的 max_workers 設為 cpu_count - 1，避免大圖多進程吃光記憶體。
- 路徑：Windows 下使用長路徑前綴 \?\ 避免 MAX_PATH 限制。
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PIL import Image

from color_utils import convert_to_srgb_for_jpg
from path_utils import as_long_path, safe_join

# 嘗試載入 HEIC 支援
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HAS_HEIF = True
except ImportError:
    HAS_HEIF = False

# 支援的輸入副檔名（小寫）
SUPPORTED_EXT = {".png", ".heic", ".heif", ".webp", ".bmp", ".tiff", ".tif", ".gif", ".jpeg", ".jpg"}

# JPG 預設品質
DEFAULT_QUALITY = 92


def _max_workers() -> int:
    """ProcessPool 建議 worker 數：cpu_count - 1，避免大圖多進程吃光記憶體。"""
    n = os.cpu_count() or 1
    return max(1, n - 1)


def _convert_one(
    input_path: str,
    output_path: Optional[str],
    quality: int,
    gif_all_frames: bool,
) -> Tuple[str, bool, Optional[str]]:
    """
    單一檔案轉換。回傳 (input_path, success, error_message)。
    output_path: 指定時寫入此路徑（會自動建立父資料夾）；為 None 時與來源同目錄。
    gif_all_frames: 若 True 且為 GIF，會將每一幀存成獨立 JPG（檔名_幀號.jpg）。
    """
    try:
        path = Path(input_path)
        if not path.is_file():
            return (input_path, False, "檔案不存在")

        open_path = as_long_path(str(path.resolve()))

        if output_path is not None:
            out_dir = str(Path(output_path).parent)
            out_stem = Path(output_path).stem
            os.makedirs(out_dir, exist_ok=True)
        else:
            out_dir = str(path.parent)
            out_stem = path.stem

        out_dir_long = as_long_path(os.path.abspath(out_dir))

        with Image.open(open_path) as img:
            if img.format == "GIF" and getattr(img, "n_frames", 1) > 1:
                if gif_all_frames:
                    for i in range(img.n_frames):
                        img.seek(i)
                        frame = img.copy()
                        rgb, _ = convert_to_srgb_for_jpg(frame)
                        out_name = f"{out_stem}_frame_{i:04d}.jpg"
                        out_file = safe_join(out_dir_long, out_name)
                        rgb.save(out_file, "JPEG", quality=quality)
                    return (input_path, True, None)
                else:
                    pass

            rgb, _ = convert_to_srgb_for_jpg(img)
            out_name = out_stem + ".jpg"
            out_file = safe_join(out_dir_long, out_name)
            rgb.save(out_file, "JPEG", quality=quality)
            return (input_path, True, None)

    except Exception as e:
        return (input_path, False, str(e))


def _collect_files(paths: List[str], recursive: bool) -> List[str]:
    """收集要轉換的檔案路徑（支援資料夾與遞迴）。"""
    collected: List[str] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            continue
        if path.is_file():
            if path.suffix.lower() in SUPPORTED_EXT:
                collected.append(str(path.resolve()))
        elif path.is_dir():
            if recursive:
                for f in path.rglob("*"):
                    if f.is_file() and f.suffix.lower() in SUPPORTED_EXT:
                        collected.append(str(f.resolve()))
            else:
                for f in path.iterdir():
                    if f.is_file() and f.suffix.lower() in SUPPORTED_EXT:
                        collected.append(str(f.resolve()))
    return collected


def _output_paths_for_files(
    files: List[str], output_dir: str, input_paths: List[str]
) -> List[Tuple[str, Optional[str]]]:
    """
    依「與來源相同的子資料夾結構」計算每個檔案的輸出路徑。
    回傳 [(input_path, output_path), ...]，output_path 為完整 JPG 路徑。
    """
    if not files or not output_dir.strip():
        return [(f, None) for f in files]

    abs_output = os.path.abspath(output_dir)
    roots: List[str] = []
    for p in input_paths:
        path = Path(p).resolve()
        if path.is_file():
            roots.append(str(path.parent))
        else:
            roots.append(str(path))

    try:
        common_base = os.path.commonpath(roots)
    except ValueError:
        common_base = os.path.dirname(roots[0]) if roots else ""

    result: List[Tuple[str, Optional[str]]] = []
    for f in files:
        try:
            rel = os.path.relpath(f, common_base)
        except ValueError:
            rel = os.path.basename(f)
        rel_dir = os.path.dirname(rel)
        stem = Path(f).stem
        jpg_name = stem + ".jpg"
        out_path = os.path.join(abs_output, rel_dir, jpg_name) if rel_dir else os.path.join(abs_output, jpg_name)
        result.append((f, out_path))

    return result


def run_conversion(
    paths: List[str],
    output_dir: Optional[str] = None,
    quality: int = DEFAULT_QUALITY,
    recursive: bool = False,
    jobs: Optional[int] = None,
    gif_all_frames: bool = False,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Tuple[int, List[Tuple[str, str]]]:
    """
    執行批次轉換。回傳 (成功數, 失敗列表 [(路徑, 錯誤訊息), ...])。
    progress_callback(current, total, path) 可選，用於 GUI 進度。
    """
    files = _collect_files(paths, recursive)
    if not files:
        return 0, []

    # 有指定輸出目錄時，依來源子資料夾結構產生輸出路徑
    file_output_pairs = _output_paths_for_files(files, output_dir or "", paths)

    workers = jobs if jobs is not None else _max_workers()
    workers = max(1, workers)
    failed: List[Tuple[str, str]] = []
    done = 0

    with ProcessPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                _convert_one,
                inp,
                out_path,
                quality,
                gif_all_frames,
            ): inp
            for inp, out_path in file_output_pairs
        }
        for fut in as_completed(futures):
            inp, ok, err = fut.result()
            done += 1
            if progress_callback:
                progress_callback(done, len(files), inp)
            if not ok:
                failed.append((inp, err or "未知錯誤"))

    return len(files) - len(failed), failed


def main_cli() -> None:
    parser = argparse.ArgumentParser(description="批次將圖片轉成 JPG（含 ICC 色彩、記憶體與路徑處理）")
    parser.add_argument("paths", nargs="+", help="檔案或資料夾路徑")
    parser.add_argument("-o", "--output-dir", default=None, help="輸出目錄（預設與來源同目錄）")
    parser.add_argument("-q", "--quality", type=int, default=DEFAULT_QUALITY, help=f"JPG 品質 1–100（預設 {DEFAULT_QUALITY}）")
    parser.add_argument("-r", "--recursive", action="store_true", help="遞迴處理子資料夾")
    parser.add_argument("-j", "--jobs", type=int, default=None, help=f"並行數（預設 cpu_count - 1，目前建議 {_max_workers()}）")
    parser.add_argument("--gif-all-frames", action="store_true", help="GIF 動畫：每一幀存成獨立 JPG（檔名_frame_0000.jpg…）")
    args = parser.parse_args()

    def progress(current: int, total: int, path: str) -> None:
        print(f"  [{current}/{total}] {path}")

    success, failed = run_conversion(
        args.paths,
        output_dir=args.output_dir,
        quality=args.quality,
        recursive=args.recursive,
        jobs=args.jobs,
        gif_all_frames=args.gif_all_frames,
        progress_callback=progress,
    )

    if not success and not failed:
        print("未找到可轉換的檔案。支援副檔名：", ", ".join(sorted(SUPPORTED_EXT)))
        sys.exit(1)
    if failed:
        print("\n失敗：")
        for path, msg in failed:
            print(f"  {path}: {msg}")
        sys.exit(1)
    print("全部完成。")


def _run_gui() -> None:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, scrolledtext
    import threading

    root = tk.Tk()
    root.title("圖片轉 JPG")
    root.minsize(420, 380)
    root.resizable(True, True)

    # 變數
    input_paths: List[str] = []
    output_dir_var = tk.StringVar()
    quality_var = tk.IntVar(value=DEFAULT_QUALITY)
    recursive_var = tk.BooleanVar(value=False)
    gif_all_var = tk.BooleanVar(value=False)
    jobs_var = tk.StringVar(value=str(_max_workers()))
    log_text = tk.StringVar()

    def add_input() -> None:
        paths = filedialog.askopenfilenames(
            title="選擇要轉換的檔案",
            filetypes=[
                ("圖片", " ".join("*" + e for e in SUPPORTED_EXT)),
                ("全部", "*.*"),
            ],
        )
        if paths:
            input_paths.extend(paths)
            _refresh_input_label()

    def add_folder() -> None:
        path = filedialog.askdirectory(title="選擇資料夾")
        if path:
            input_paths.append(path)
            _refresh_input_label()

    def _refresh_input_label() -> None:
        total = len(input_paths)
        lbl_input["text"] = f"已選：{total} 個檔案/資料夾" if total else "未選擇"

    def clear_input() -> None:
        input_paths.clear()
        _refresh_input_label()

    def choose_output() -> None:
        path = filedialog.askdirectory(title="選擇輸出資料夾（留空則與來源同目錄）")
        if path:
            output_dir_var.set(path)

    def run_convert() -> None:
        if not input_paths:
            messagebox.showwarning("提示", "請先選擇要轉換的檔案或資料夾。")
            return
        try:
            q = quality_var.get()
            if q < 1 or q > 100:
                raise ValueError("品質請設為 1–100")
            j = jobs_var.get().strip()
            jobs = int(j) if j else None
        except ValueError as e:
            messagebox.showerror("設定錯誤", str(e))
            return

        out = output_dir_var.get().strip() or None
        txt_log.delete("1.0", tk.END)
        btn_run["state"] = "disabled"

        def work() -> None:
            log_lines: List[str] = []

            def progress_cb(current: int, total: int, path: str) -> None:
                line = f"[{current}/{total}] {path}\n"
                log_lines.append(line)
                root.after(0, lambda: _append_log(line))

            def _append_log(line: str) -> None:
                txt_log.insert(tk.END, line)
                txt_log.see(tk.END)

            success_count, failed_list = run_conversion(
                input_paths,
                output_dir=out,
                quality=quality_var.get(),
                recursive=recursive_var.get(),
                jobs=jobs,
                gif_all_frames=gif_all_var.get(),
                progress_callback=progress_cb,
            )
            summary = f"\n完成：成功 {success_count} 個"
            if failed_list:
                summary += f"，失敗 {len(failed_list)} 個\n"
                for path, msg in failed_list:
                    summary += f"  失敗: {path}\n    {msg}\n"
            else:
                summary += "\n"
            root.after(0, lambda: _finish(summary, failed_list))

        def _finish(summary: str, failed_list: List[Tuple[str, str]]) -> None:
            txt_log.insert(tk.END, summary)
            txt_log.see(tk.END)
            btn_run["state"] = "normal"
            if not failed_list:
                messagebox.showinfo("完成", f"轉換完成，共 {summary.split()[2]} 個檔案。")
            else:
                messagebox.showwarning("完成", f"部分失敗：{len(failed_list)} 個，詳見下方記錄。")

        threading.Thread(target=work, daemon=True).start()

    # 版面
    frm = ttk.Frame(root, padding=10)
    frm.pack(fill=tk.BOTH, expand=True)

    ttk.Label(frm, text="來源（檔案或資料夾）").grid(row=0, column=0, sticky=tk.W, pady=(0, 4))
    row1 = ttk.Frame(frm)
    row1.grid(row=1, column=0, sticky=tk.EW, pady=(0, 8))
    frm.columnconfigure(0, weight=1)
    ttk.Button(row1, text="加入檔案", command=add_input).pack(side=tk.LEFT, padx=(0, 4))
    ttk.Button(row1, text="加入資料夾", command=add_folder).pack(side=tk.LEFT, padx=(0, 4))
    ttk.Button(row1, text="清空", command=clear_input).pack(side=tk.LEFT)
    lbl_input = ttk.Label(row1, text="未選擇")
    lbl_input.pack(side=tk.LEFT, padx=(12, 0))

    ttk.Label(frm, text="輸出資料夾（選填，預設與來源相同）").grid(row=2, column=0, sticky=tk.W, pady=(0, 4))
    row_out = ttk.Frame(frm)
    row_out.grid(row=3, column=0, sticky=tk.EW, pady=(0, 8))
    ttk.Entry(row_out, textvariable=output_dir_var, width=45).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
    ttk.Button(row_out, text="選擇…", command=choose_output).pack(side=tk.LEFT)

    opts = ttk.Frame(frm)
    opts.grid(row=4, column=0, sticky=tk.W, pady=(0, 8))
    ttk.Label(opts, text="JPG 品質 (1–100):").pack(side=tk.LEFT, padx=(0, 4))
    ttk.Spinbox(opts, from_=1, to=100, textvariable=quality_var, width=5).pack(side=tk.LEFT, padx=(0, 12))
    ttk.Checkbutton(opts, text="遞迴子資料夾", variable=recursive_var).pack(side=tk.LEFT, padx=(0, 12))
    ttk.Checkbutton(opts, text="GIF 每幀存成獨立 JPG", variable=gif_all_var).pack(side=tk.LEFT, padx=(0, 12))
    ttk.Label(opts, text="並行數:").pack(side=tk.LEFT, padx=(0, 4))
    ttk.Entry(opts, textvariable=jobs_var, width=4).pack(side=tk.LEFT)

    btn_run = ttk.Button(frm, text="開始轉換", command=run_convert)
    btn_run.grid(row=5, column=0, pady=(0, 8))

    ttk.Label(frm, text="記錄").grid(row=6, column=0, sticky=tk.W, pady=(0, 4))
    txt_log = scrolledtext.ScrolledText(frm, height=10, width=55, state=tk.NORMAL)
    txt_log.grid(row=7, column=0, sticky=tk.NSEW, pady=(0, 0))
    frm.rowconfigure(7, weight=1)

    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _run_gui()
    else:
        main_cli()
