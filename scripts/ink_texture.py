import cv2
import pymupdf as fitz
import numpy as np

def overlay_with_ink_texture(bg_page, rl_page, dpi=250, ink_bgr=(46, 38, 36), seed=42):
    """将 ReportLab 纯手写层栅格化并添加微弱洇墨与出墨不均，再叠回原 PDF 页面。"""
    rng = np.random.default_rng(seed)
    pix = rl_page.get_pixmap(dpi=dpi, alpha=True)
    rgba = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 4).copy()

    # 1. 仅对 alpha 通道做极轻高斯模糊（模拟微弱洇墨，避免边缘出现黑边）
    alpha = (rgba[:, :, 3] - rgba[:, :, :3].min(axis=2)).astype(np.float32) / 255.0 * 1.16
    alpha = np.minimum(alpha, rgba[:, :, 3]/np.float32(255))
    alpha = cv2.GaussianBlur(alpha, (3, 3), sigmaX=0.45)

    # 2. 低频随机透明度波动（模拟中性笔出墨偶尔偏淡）
    small = rng.uniform(0.84, 1.0, (max(4, pix.height // 28), max(4, pix.width // 28))).astype(np.float32)
    noise = cv2.resize(small, (pix.width, pix.height), interpolation=cv2.INTER_CUBIC)
    alpha = np.clip(alpha * noise, 0.0, 1.0)

    # 3. 统一回填深灰蓝黑墨色并转 BGRA（如果该层含彩图，需先把彩图分离出来单独叠加）
    bgra = np.zeros_like(rgba)
    mask = alpha > 0.01
    bgra[mask, :3] = ink_bgr
    bgra[:, :, 3] = (alpha * 255).astype(np.uint8)

    ok, buf = cv2.imencode(".png", bgra)
    if ok:
        bg_page.insert_image(bg_page.rect, stream=buf.tobytes(), overlay=True, keep_proportion=False)
    else:
        raise RuntimeError("墨迹层编码失败")
