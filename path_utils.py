# path_utils.py - Windows 長路徑與路徑規範
"""
在 Windows 下，深度巢狀資料夾可能觸發 MAX_PATH（260）限制。
使用 \\?\ 前綴可支援長路徑，並確保路徑處理符合規範。
"""
import os
import sys


def as_long_path(path: str) -> str:
    """
    在 Windows 上將路徑轉為支援長路徑的形式（\\?\ 前綴）。
    若路徑已是 \\?\ 開頭或非 Windows，則原樣回傳。
    """
    if sys.platform != "win32":
        return path
    path = os.path.normpath(path)
    if path.startswith("\\\\?\\"):
        return path
    # 相對路徑先轉絕對路徑再加前綴
    if not os.path.isabs(path):
        path = os.path.abspath(path)
    if path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):
        # UNC 路徑: \\server\share -> \\?\UNC\server\share
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path


def safe_join(base: str, *parts: str) -> str:
    """組合路徑並正規化，適用長路徑。"""
    out = os.path.normpath(os.path.join(base, *parts))
    if sys.platform == "win32" and not out.startswith("\\\\?\\"):
        out = as_long_path(out)
    return out
