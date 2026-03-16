# color_utils.py - 色彩空間管理（ICC Profile / P3 / CMYK）
"""
從 PNG、HEIC 等轉 JPG 時，若影像帶有 P3 或 CMYK 等 ICC Profile，
透過 ImageCms 轉換至 sRGB 以達較精準色彩還原。
"""
from io import BytesIO
from typing import Optional, Tuple

from PIL import Image, ImageCms


# 內建 sRGB 描述檔（JPG 輸出用）
_srgb_profile: Optional[ImageCms.ImageCmsProfile] = None


def _get_srgb_profile() -> ImageCms.ImageCmsProfile:
    global _srgb_profile
    if _srgb_profile is None:
        _srgb_profile = ImageCms.createProfile("sRGB")
    return _srgb_profile


def needs_icc_conversion(img: Image.Image) -> bool:
    """判斷是否需做 ICC 轉換（有內嵌 profile 且非 sRGB 或為 CMYK）。"""
    if img.mode == "CMYK":
        return True
    icc = img.info.get("icc_profile")
    if not icc:
        return False
    try:
        profile = ImageCms.ImageCmsProfile(BytesIO(icc))
        # 可依需求擴充：比對 profile 是否為 sRGB，這裡保守處理有 profile 就轉
        return True
    except Exception:
        return False


def convert_to_srgb_for_jpg(img: Image.Image) -> Tuple[Image.Image, bool]:
    """
    將影像轉為適合存成 JPG 的 sRGB RGB 影像。
    若有內嵌 ICC（如 P3、CMYK），用 ImageCms 轉換；否則僅做模式轉換（如 RGBA->RGB）。
    回傳 (轉換後的影像, 是否曾做過 ICC 轉換)。
    """
    did_icc = False
    out = img

    # CMYK 或帶 ICC 的影像：用 ImageCms 轉 sRGB
    if img.mode == "CMYK":
        in_prof = None
        raw_icc = img.info.get("icc_profile")
        if raw_icc:
            try:
                in_prof = ImageCms.ImageCmsProfile(BytesIO(raw_icc))
            except Exception:
                pass
        if in_prof is None:
            # 無內嵌 profile 時，用 Pillow 內建 CMYK -> RGB（較不精準但可用）
            out = img.convert("RGB")
        else:
            srgb = _get_srgb_profile()
            out = ImageCms.profileToProfile(
                img, in_prof, srgb,
                renderingIntent=ImageCms.Intent.PERCEPTUAL,
                outputMode="RGB"
            )
            did_icc = True
    elif needs_icc_conversion(img):
        try:
            in_prof = ImageCms.ImageCmsProfile(BytesIO(img.info.get("icc_profile")))
            srgb = _get_srgb_profile()
            out = ImageCms.profileToProfile(
                img, in_prof, srgb,
                renderingIntent=ImageCms.Intent.PERCEPTUAL,
                outputMode="RGB"
            )
            did_icc = True
        except Exception:
            # ICC 轉換失敗時 fallback 一般模式轉換
            out = img.convert("RGB") if img.mode != "RGB" else img
    else:
        if img.mode == "RGBA":
            out = img.convert("RGB")  # 白底
        elif img.mode != "RGB":
            out = img.convert("RGB")

    return out, did_icc
