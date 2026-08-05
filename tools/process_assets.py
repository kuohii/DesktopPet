"""AI 动图素材处理：视频/GIF → 透明 PNG 帧序列

用法:
    python tools/process_assets.py <输入文件> <状态> [选项]

状态: idle(待机) | wink(眨眼) | native(吐舌) | sleep(休眠) | drag(拖拽) | notice(提醒) | happy(开心) | click(点击)
选项:
    --mode green|rembg  抠图方式（默认 green：绿幕抠图；rembg：AI 自动抠像）
    --fps N             输出帧率（默认 12）
    --size WxH          画布尺寸（等比缩放居中，默认保持原尺寸）
    --out 目录           输出根目录（默认 assets）

素材要求（用即梦 / 可灵 / 豆包等 AI 工具生成）:
    - 提示词：角色全身或半身、正面、动作幅度小且可循环（眨眼、呼吸、轻微摆头），镜头固定
    - 背景：选择"纯色背景（优先绿色）"，能直接导出透明背景更好
    - 时长 2-4 秒，生成后执行:
      python tools/process_assets.py 视频.mp4 idle --mode green
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np


def read_frames(path):
    path = str(path)
    if path.lower().endswith(".gif"):
        from PIL import Image, ImageSequence
        img = Image.open(path)
        return [np.array(f.convert("RGB"))[:, :, ::-1] for f in ImageSequence.Iterator(img)]
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"无法打开文件: {path}")
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return frames


def sample_frames(frames, max_frames=48):
    """均匀采样，保持动作节奏，避免帧数过多"""
    n = len(frames)
    if n <= max_frames:
        return frames
    step = n / max_frames
    return [frames[int(i * step)] for i in range(max_frames)]


def chroma_key(frame):
    """绿幕抠图 → BGRA

    背景必然贴着画面边缘，从四边种子点泛洪填充（带颜色容差）能抓到
    AI 视频里渐变/偏色的所有背景色；再并上 HSV 绿色掩码兜底。
    """
    h, w = frame.shape[:2]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    green_mask = cv2.inRange(hsv, (35, 40, 40), (85, 255, 255))

    fill = np.zeros((h + 2, w + 2), np.uint8)
    bgr = frame.copy()
    flags = 8 | cv2.FLOODFILL_MASK_ONLY | (255 << 8)
    step_x = max(1, w // 40)
    step_y = max(1, h // 40)
    for x in range(0, w, step_x):
        for y in (0, h - 1):
            if not fill[y + 1, x + 1]:
                cv2.floodFill(bgr, fill, (x, y), 0,
                              loDiff=(30, 30, 30), upDiff=(30, 30, 30), flags=flags)
    for y in range(0, h, step_y):
        for x in (0, w - 1):
            if not fill[y + 1, x + 1]:
                cv2.floodFill(bgr, fill, (x, y), 0,
                              loDiff=(30, 30, 30), upDiff=(30, 30, 30), flags=flags)
    flood_bg = fill[1:-1, 1:-1] == 255

    bg = flood_bg | (green_mask > 0)
    green_ratio = bg.mean()
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8), iterations=1)
    alpha = cv2.GaussianBlur(alpha.astype(np.float32), (5, 5), 0)
    bgra = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = alpha
    return bgra, green_ratio


def bg_aware_key(frame):
    """背景感知抠图：不预设"什么颜色是人/背景"。

    1. 采样四边像素的颜色分布 → 背景主色（绿青渐变这种多色背景取众数簇）
    2. 与背景色差异大的像素 → 前景（人物暖色、衣服、深色头发都保住）
    3. 边缘泛洪兜底，清理与背景连通的区域
    """
    h, w = frame.shape[:2]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h_, s, v = hsv[..., 0].astype(np.int16), hsv[..., 1].astype(np.int16), hsv[..., 2].astype(np.int16)

    # 采样四边（各取 3px 宽）
    edge_px = np.concatenate([frame[:3].reshape(-1, 3),
                              frame[-3:].reshape(-1, 3),
                              frame[:, :3].reshape(-1, 3),
                              frame[:, -3:].reshape(-1, 3)])
    edge_hsv = cv2.cvtColor(edge_px[None, ...], cv2.COLOR_BGR2HSV)[0]
    eh, es, ev = edge_hsv[..., 0].astype(np.int16), edge_hsv[..., 1].astype(np.int16), edge_hsv[..., 2].astype(np.int16)
    # 色相量化成 12 簇统计
    hue_cluster = (eh // 15).astype(np.int16)
    counts = np.bincount(hue_cluster, minlength=12)
    main_cluster = int(counts.argmax())
    # 背景主色的典型色相和范围
    cluster_px = edge_hsv[hue_cluster == main_cluster]
    bg_h_mid = int(cluster_px[:, 0].mean())
    bg_s_mid = int(cluster_px[:, 1].mean())
    bg_v_mid = int(cluster_px[:, 2].mean())
    print(f"  背景主簇: H={main_cluster*15}-{main_cluster*15+14} 均值(H={bg_h_mid},S={bg_s_mid},V={bg_v_mid})")

    # 背景判定：色相高度接近 ±12（背景渐变），且饱和度接近背景
    hue_dist = np.minimum(abs(h_ - bg_h_mid), 180 - abs(h_ - bg_h_mid))
    bg = (hue_dist <= 12) & (abs(s - bg_s_mid) < 80) & (v > 40)
    # 深色（头发/衣服阴影）也算前景
    dark = v < 70
    fg_strong = ~bg & ~dark & (s > 40)

    # 连通域判定背景：只有连接到画面边缘的背景色块才是真背景
    # 注意：不能用 connectedComponentsWithStats 的 stats[0]，0 是"假背景"标签
    # 会包含散布前景，改用 connectedComponents 的标签图逐标签判断触边
    n, labels = cv2.connectedComponents((bg > 0).astype(np.uint8), 8)
    h_conn = np.zeros((h, w), bool)
    touch = set()
    touch.update(labels[0, :])   # 顶边
    touch.update(labels[-1, :])  # 底边
    touch.update(labels[:, 0])   # 左边
    touch.update(labels[:, -1])  # 右边
    for lab in touch:
        if lab != 0:
            h_conn |= (labels == lab)
    bg_final = bg & h_conn
    # 被背景包围的孤立亮色小孔（人物内部的反光/饰品）视为前景，保留
    fg_strong |= (~bg_final) & (s > 40)

    alpha = np.zeros((h, w), np.uint8)
    alpha[fg_strong] = 255
    alpha[bg_final] = 0
    alpha[~fg_strong & ~bg_final] = 128   # 不明区域，交给形态学判定
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(alpha.astype(np.float32), (3, 3), 0)
    bgra = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = alpha
    return bgra


def hue_key(frame):
    """色相分离抠图：暖色人物（粉/肤/橙）+ 深色发 vs 冷色渐变背景（绿→青蓝）

    1. 暖色/深色像素强制前景（保住粉色裙、肤色、头发）
    2. 冷色背景像素强制透明（清掉绿青蓝渐变）
    3. 剩余不明像素（浅色/白色）由边缘泛洪判定：连到边缘=背景
    """
    h, w = frame.shape[:2]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h_, s, v = hsv[..., 0].astype(np.int16), hsv[..., 1].astype(np.int16), hsv[..., 2].astype(np.int16)

    # 前景：粉色/红 (H 300-360 或 0-15)、肤色橙 (H 15-40)、深色 (V<90)
    warm = (((h_ >= 300) | (h_ < 15)) & (s > 40)) | ((h_ >= 15) & (h_ < 40) & (s > 30)) | (v < 90)
    # 背景：绿-青蓝 (H 85-220)
    cool = (h_ >= 85) & (h_ <= 220) & (s > 30) & (v > 60)

    # 边缘泛洪标记背景（低容差，避免蔓延进人物）
    fill = np.zeros((h + 2, w + 2), np.uint8)
    bgr = frame.copy()
    flags = 8 | cv2.FLOODFILL_MASK_ONLY | (255 << 8)
    step = max(2, min(w, h) // 80)
    for x in range(0, w, step):
        for y in (0, h - 1):
            if not fill[y + 1, x + 1] and not cool[y, x] and not warm[y, x]:
                cv2.floodFill(bgr, fill, (x, y), 0, loDiff=(18, 18, 18), upDiff=(18, 18, 18), flags=flags)
    for y in range(0, h, step):
        for x in (0, w - 1):
            if not fill[y + 1, x + 1] and not cool[y, x] and not warm[y, x]:
                cv2.floodFill(bgr, fill, (x, y), 0, loDiff=(18, 18, 18), upDiff=(18, 18, 18), flags=flags)
    edge_bg = fill[1:-1, 1:-1] == 255

    bg = cool | edge_bg
    alpha = np.where(warm, 255, 0).astype(np.uint8)
    # 不明区域（非暖非冷）就近判定：保留前景内部的，去掉背景侧的
    alpha[~warm & ~cool] = 128
    alpha[bg & ~warm] = 0
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(alpha.astype(np.float32), (3, 3), 0)
    bgra = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = alpha
    return bgra


def grabcut_key(frame):
    """grabCut 前景分割：自动分离人物与背景，适合渐变/复杂背景

    用掩码初始化：边缘一圈标为背景，中心大区域标为可能前景，
    保证头发/裙摆等靠近边缘的部位不会被初始框排除。
    """
    h, w = frame.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    edge = max(4, min(h, w) // 100)
    mask[:edge, :] = cv2.GC_BGD
    mask[-edge:, :] = cv2.GC_BGD
    mask[:, :edge] = cv2.GC_BGD
    mask[:, -edge:] = cv2.GC_BGD
    rx, ry = int(w * 0.04), int(h * 0.04)
    rw, rh = int(w * 0.92), int(h * 0.92)
    mask[ry:ry + rh, rx:rx + rw] = cv2.GC_PR_FGD
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(frame, mask, None, bgd, fgd, 5, cv2.GC_INIT_WITH_MASK)
    fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(fg.astype(np.float32), (5, 5), 0)
    bgra = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = alpha
    return bgra


def rembg_remove(frame):
    try:
        from rembg import remove
    except ImportError:
        raise SystemExit("未安装 rembg，请先执行: pip install rembg onnxruntime")
    return np.array(remove(frame))  # RGBA


def fix_edge_dark(rgba, threshold=100):
    """修复 AI 抠图边缘泛黑（黑边）。

    rembg 会把绿幕背景混进边缘半透明带，导致整圈边缘发黑。
    方案：边缘像素颜色用内部实心像素填充，alpha 二值化后轻羽化，
    黑边彻底消除（卡通角色边缘瘦 1px 视觉无感）。
    """
    from scipy import ndimage
    a = rgba[:, :, 3].astype(np.float32)
    rgb = rgba[:, :, :3]
    mask = a > threshold
    if not mask.any():
        return rgba
    solid = ndimage.binary_erosion(mask, iterations=1)
    solid = solid if solid.any() else mask
    out = rgb.copy()
    idxs = np.argwhere(mask & ~solid)
    if len(idxs):
        dist, nearest = ndimage.distance_transform_edt(~solid, return_indices=True)
        for ch in range(3):
            vals = rgb[nearest[0][idxs[:, 0], idxs[:, 1]],
                       nearest[1][idxs[:, 0], idxs[:, 1]], ch]
            out[idxs[:, 0], idxs[:, 1], ch] = vals
    dist_in = ndimage.distance_transform_edt(mask)
    a2 = np.where(mask, np.clip(255 * dist_in, 0, 255), 0).astype(np.uint8)
    a2[a2 < 40] = 0
    return np.dstack([out, a2]).astype(np.uint8)


def crop_to_content(bgra, margin=0.08):
    """按不透明内容裁剪并四周留边，避免头发/裙摆贴边被切"""
    a = bgra[..., 3]
    ys, xs = np.where(a > 30)
    if len(xs) == 0:
        return bgra
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    bh, bw = bgra.shape[:2]
    dy = int((y1 - y0) * margin)
    dx = int((x1 - x0) * margin)
    y0, y1 = max(0, y0 - dy), min(bh, y1 + dy)
    x0, x1 = max(0, x0 - dx), min(bw, x1 + dx)
    return bgra[y0:y1, x0:x1]


def fit_canvas(bgra, size, max_height_ratio=0.85):
    """等比缩放居中；人物高度最多占画布 max_height_ratio，保证上下留白
    （素材人物填满画面时裙摆/头发贴边，压缩后自然留出空隙）"""
    if size is None:
        return bgra
    bgra = crop_to_content(bgra)
    W, H = size
    h, w = bgra.shape[:2]
    scale = min(W / w, (H * max_height_ratio) / h, 1.0)
    canvas = np.zeros((H, W, 4), np.uint8)
    if scale < 1:
        resized = cv2.resize(bgra, (max(1, int(w * scale)), max(1, int(h * scale))),
                             interpolation=cv2.INTER_AREA)
    else:
        resized = bgra
    h2, w2 = resized.shape[:2]
    x0, y0 = (W - w2) // 2, (H - h2) // 2
    canvas[y0:y0 + h2, x0:x0 + w2] = resized
    return canvas


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("input")
    ap.add_argument("state")
    ap.add_argument("--mode", choices=["green", "rembg", "cut", "hue", "bgaware"], default="green")
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--size")
    ap.add_argument("--out", default="assets")
    args = ap.parse_args()

    if args.state not in ("idle", "click", "notice", "wink", "native", "sleep", "drag", "happy"):
        raise SystemExit("状态必须是 idle / click / notice / wink / native / sleep / drag / happy")
    size = None
    if args.size:
        parts = args.size.lower().split("x")
        if len(parts) != 2:
            raise SystemExit("--size 格式应为 WxH，例如 300x400")
        size = (int(parts[0]), int(parts[1]))

    frames = sample_frames(read_frames(args.input))
    if not frames:
        raise SystemExit("文件中没有读取到画面帧")
    print(f"读取 {len(frames)} 帧，开始{'绿幕抠图' if args.mode == 'green' else 'AI 抠像'}…")

    out_dir = Path(args.out) / args.state
    out_dir.mkdir(parents=True, exist_ok=True)
    mode_name = {"green": "绿幕抠图", "rembg": "AI 抠像", "cut": "前景分割",
                 "hue": "色相分离", "bgaware": "背景感知"}[args.mode]
    print(f"读取 {len(frames)} 帧，开始{mode_name}…")
    if args.mode in ("cut", "hue", "bgaware"):
        frames = [cv2.resize(f, (min(f.shape[1], 300), min(f.shape[0], 400)),
                             interpolation=cv2.INTER_AREA) for f in frames]

    out_dir = Path(args.out) / args.state
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(frames):
        if args.mode == "green":
            bgra, ratio = chroma_key(f)
            if i == 0 and ratio < 0.05:
                print("警告：画面中绿色占比很低，可能不是绿幕素材，"
                      "建议改用 --mode cut")
        elif args.mode == "cut":
            bgra = grabcut_key(f)
        elif args.mode == "hue":
            bgra = hue_key(f)
        elif args.mode == "bgaware":
            bgra = bg_aware_key(f)
        else:
            bgra = rembg_remove(f)
        bgra = fit_canvas(bgra, size)
        # 边缘修复必须在 resize 之后：resize 插值会重新引入黑边
        if args.mode == "rembg":
            bgra = fix_edge_dark(bgra)
        cv2.imwrite(str(out_dir / f"frame_{i:03d}.png"), bgra)
    print(f"完成：{len(frames)} 帧 → {out_dir}（重启桌宠生效）")


if __name__ == "__main__":
    main()
