import re
import cv2
import numpy as np

# ============================================================
# Config
# ============================================================
VIDEO_PATH = "bball_clip.mp4"
BALL_TXT_PATH = "ball_positions.txt"
OUTPUT_PATH = "clip_vertical1v2.mp4"

# Detection filtering
MIN_CONFIDENCE = 0.50
OUTLIER_MAX_JUMP = 120

# Anchor stabilization
ANCHOR_MEDIAN_WINDOW = 5   # median over nearby detected points

# Final track smoothing
TRACK_SMOOTH_PASSES = 2    # 1 or 2 usually enough

# Prevent only very large crop jumps
MAX_STEP = 42.0            # pixels per frame

FOURCC = "mp4v"


# ============================================================
# Parsing
# ============================================================
def parse_ball_positions(txt_path):
    """
    Parse lines like:
      frame 12: ball center=(1292.0, 490.0) conf=0.847
      frame 13: no ball

    Returns:
      frame_to_x:    dict[int, float]
      frame_to_conf: dict[int, float]
      max_frame_idx: int
    """
    frame_to_x = {}
    frame_to_conf = {}
    max_frame_idx = -1

    line_with_ball = re.compile(
        r"frame\s+(\d+):\s+ball center=\(([-\d.]+),\s*([-\d.]+)\)\s+conf=([-\d.]+)",
        re.IGNORECASE,
    )
    line_no_ball = re.compile(
        r"frame\s+(\d+):\s+no ball",
        re.IGNORECASE,
    )

    with open(txt_path, "r") as f:
        for raw_line in f:
            line = raw_line.strip()

            m = line_with_ball.match(line)
            if m:
                frame_idx = int(m.group(1))
                x = float(m.group(2))
                conf = float(m.group(4))

                frame_to_x[frame_idx] = x
                frame_to_conf[frame_idx] = conf
                max_frame_idx = max(max_frame_idx, frame_idx)
                continue

            m = line_no_ball.match(line)
            if m:
                frame_idx = int(m.group(1))
                max_frame_idx = max(max_frame_idx, frame_idx)

    return frame_to_x, frame_to_conf, max_frame_idx


# ============================================================
# Filtering
# ============================================================
def filter_low_confidence(frame_to_x, frame_to_conf, min_conf=0.50):
    cleaned = {}
    for frame_idx, x in frame_to_x.items():
        conf = frame_to_conf.get(frame_idx, 0.0)
        if conf >= min_conf:
            cleaned[frame_idx] = x
    return cleaned


def reject_outliers(frame_to_x, max_jump=120):
    """
    Simple local consistency rule:
    if current point is far from both neighbors, but neighbors are near each other,
    drop the current point.
    """
    frames = sorted(frame_to_x.keys())
    if len(frames) < 3:
        return dict(frame_to_x)

    keep = set(frames)

    for i in range(1, len(frames) - 1):
        f_prev = frames[i - 1]
        f_cur = frames[i]
        f_next = frames[i + 1]

        x_prev = frame_to_x[f_prev]
        x_cur = frame_to_x[f_cur]
        x_next = frame_to_x[f_next]

        if abs(x_cur - x_prev) > max_jump and abs(x_cur - x_next) > max_jump:
            if abs(x_prev - x_next) < max_jump:
                keep.discard(f_cur)

    return {f: frame_to_x[f] for f in frames if f in keep}


# ============================================================
# Anchor stabilization
# ============================================================
def median_smooth_anchors(frame_to_x, window=5):
    """
    Smooth only the detected anchor positions using a rolling median
    over nearby detections (not all frames).
    """
    frames = sorted(frame_to_x.keys())
    if len(frames) == 0:
        return {}

    xs = np.array([frame_to_x[f] for f in frames], dtype=np.float32)

    if window < 1:
        return dict(frame_to_x)
    if window % 2 == 0:
        window += 1

    half = window // 2
    smoothed_xs = []

    for i in range(len(xs)):
        lo = max(0, i - half)
        hi = min(len(xs), i + half + 1)
        med = float(np.median(xs[lo:hi]))
        smoothed_xs.append(med)

    return {f: x for f, x in zip(frames, smoothed_xs)}


# ============================================================
# Full-track interpolation
# ============================================================
def interpolate_all_x_linear(frame_to_x, total_frames):
    """
    Fill all missing frames with plain linear interpolation.
    Ends are held constant.
    """
    x_all = np.full(total_frames, np.nan, dtype=np.float32)

    for frame_idx, x in frame_to_x.items():
        if 0 <= frame_idx < total_frames:
            x_all[frame_idx] = x

    valid = np.where(~np.isnan(x_all))[0]
    if len(valid) == 0:
        raise RuntimeError("No valid ball x positions found.")

    if len(valid) == 1:
        x_all[:] = x_all[valid[0]]
        return x_all

    first_valid = valid[0]
    last_valid = valid[-1]

    x_all[:first_valid] = x_all[first_valid]
    x_all[last_valid + 1:] = x_all[last_valid]

    missing = np.isnan(x_all)
    x_all[missing] = np.interp(
        np.where(missing)[0],
        np.where(~missing)[0],
        x_all[~missing]
    )

    return x_all.astype(np.float32)


# ============================================================
# Final track smoothing
# ============================================================
def triangular_smooth(x, passes=2):
    """
    Very light centered smoothing.
    This is gentler than heavy spline/filter approaches.
    """
    kernel = np.array([1, 2, 3, 2, 1], dtype=np.float32)
    kernel = kernel / kernel.sum()

    out = x.astype(np.float32).copy()

    for _ in range(max(0, passes)):
        pad = len(kernel) // 2
        padded = np.pad(out, (pad, pad), mode="edge")
        out = np.convolve(padded, kernel, mode="valid").astype(np.float32)

    return out


def limit_step_size(x, max_step=28.0):
    """
    Only prevents very large frame-to-frame jumps.
    Keeps ordinary motion mostly untouched.
    """
    if len(x) == 0:
        return x

    out = np.zeros_like(x, dtype=np.float32)
    out[0] = x[0]

    for i in range(1, len(x)):
        delta = x[i] - out[i - 1]
        delta = float(np.clip(delta, -max_step, max_step))
        out[i] = out[i - 1] + delta

    return out


# ============================================================
# Crop helpers
# ============================================================
def xcenter_to_crop_left(x_center, frame_w, crop_w):
    left = int(round(x_center - crop_w / 2))
    left = max(0, min(left, frame_w - crop_w))
    return left


# ============================================================
# Main
# ============================================================
def main():
    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {VIDEO_PATH}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    crop_w = int(round(frame_h * 9 / 16))
    crop_h = frame_h

    print(f"Video: {frame_w}x{frame_h}, frames={total_frames}, fps={fps}")
    print(f"Crop: {crop_w}x{crop_h}")

    frame_to_x, frame_to_conf, _ = parse_ball_positions(BALL_TXT_PATH)
    print(f"Parsed {len(frame_to_x)} ball detections from text file.")

    frame_to_x = filter_low_confidence(
        frame_to_x,
        frame_to_conf,
        min_conf=MIN_CONFIDENCE,
    )
    print(f"Remaining after confidence filter: {len(frame_to_x)} detections")

    frame_to_x = reject_outliers(
        frame_to_x,
        max_jump=OUTLIER_MAX_JUMP,
    )
    print(f"Remaining after outlier rejection: {len(frame_to_x)} detections")

    frame_to_x = median_smooth_anchors(
        frame_to_x,
        window=ANCHOR_MEDIAN_WINDOW,
    )
    print(f"Applied anchor median smoothing.")

    x_all = interpolate_all_x_linear(
        frame_to_x,
        total_frames,
    )

    x_all = triangular_smooth(
        x_all,
        passes=TRACK_SMOOTH_PASSES,
    )

    x_all = limit_step_size(
        x_all,
        max_step=MAX_STEP,
    )

    # keep crop center inside frame
    min_center = crop_w / 2
    max_center = frame_w - crop_w / 2
    x_all = np.clip(x_all, min_center, max_center)

    fourcc = cv2.VideoWriter_fourcc(*FOURCC)
    writer = cv2.VideoWriter(OUTPUT_PATH, fourcc, fps, (crop_w, crop_h))

    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        x_center = float(x_all[frame_idx])
        left = xcenter_to_crop_left(x_center, frame_w, crop_w)
        right = left + crop_w

        crop = frame[:, left:right]

        if crop.shape[0] != crop_h or crop.shape[1] != crop_w:
            raise RuntimeError(
                f"Bad crop at frame {frame_idx}: got {crop.shape}, expected ({crop_h}, {crop_w}, 3)"
            )

        writer.write(crop)
        frame_idx += 1

    cap.release()
    writer.release()
    print(f"Saved output to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()