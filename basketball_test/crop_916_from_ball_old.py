import re
import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.signal import savgol_filter

# -----------------------------
# Settings
# -----------------------------
VIDEO_PATH = "bball_clip2.mp4"
BALL_TXT_PATH = "ball_positions2.txt"   # paste your frame output into this file
OUTPUT_PATH = "clip_vertical2.mp4"

# Original video size expected from your logs
FRAME_W = 1920
FRAME_H = 1080

# 9:16 crop using full original height
CROP_W = int(round(FRAME_H * 9 / 16))   # 608
CROP_H = FRAME_H

# Outlier filtering / smoothing params
MAX_JUMP = 100          # max allowed x jump between nearby detected frames
SMOOTH_WINDOW = 11      # odd number; moving average window
USE_CONFIDENCE = False  # set True later if you want to weight by confidence


# -----------------------------
# Parse ball text file
# -----------------------------
def parse_ball_positions(txt_path):
    """
    Returns:
        frame_to_x: dict[int, float]
        max_frame_idx: int
    """
    frame_to_x = {}
    max_frame_idx = -1

    line_with_ball = re.compile(
        r"frame\s+(\d+):\s+ball center=\(([-\d.]+),\s*([-\d.]+)\)\s+conf=([-\d.]+)",
        re.IGNORECASE
    )
    line_no_ball = re.compile(r"frame\s+(\d+):\s+no ball", re.IGNORECASE)

    with open(txt_path, "r") as f:
        for raw_line in f:
            line = raw_line.strip()

            m = line_with_ball.match(line)
            if m:
                frame_idx = int(m.group(1))
                x = float(m.group(2))
                conf = float(m.group(4))
                max_frame_idx = max(max_frame_idx, frame_idx)

                # For now just store x
                frame_to_x[frame_idx] = x
                continue

            m = line_no_ball.match(line)
            if m:
                frame_idx = int(m.group(1))
                max_frame_idx = max(max_frame_idx, frame_idx)

    return frame_to_x, max_frame_idx


# -----------------------------
# Remove obvious outliers
# -----------------------------
def reject_outliers(frame_to_x, max_jump=120):
    """
    Simple local consistency filter.
    Drops a point if it is far from both neighbors while the neighbors
    are relatively close to each other.
    """
    frames = sorted(frame_to_x.keys())
    
    keep = set(frames)

    for i in range(1, len(frames) - 1):
        f_prev, f_cur, f_next = frames[i - 1], frames[i], frames[i + 1]
        x_prev = frame_to_x[f_prev]
        x_cur = frame_to_x[f_cur]
        x_next = frame_to_x[f_next]

        if abs(x_cur - x_prev) > max_jump and abs(x_cur - x_next) > max_jump:
            if abs(x_prev - x_next) < max_jump:
                keep.discard(f_cur)

    cleaned = {f: frame_to_x[f] for f in frames if f in keep}
    return cleaned


# -----------------------------
# Interpolate x for all frames
# -----------------------------
def interpolate_all_x(frame_to_x, total_frames):
    """
    Returns x_all: np.array shape [total_frames]
    Missing values are linearly interpolated.
    Ends are forward/backward filled.
    """
    x_all = np.full(total_frames, np.nan, dtype=np.float32)

    for f, x in frame_to_x.items():
        if 0 <= f < total_frames:
            x_all[f] = x

    valid = np.where(~np.isnan(x_all))[0]
    if len(valid) == 0:
        raise RuntimeError("No valid ball x positions found.")

    # Fill before first valid and after last valid
    first_valid = valid[0]
    last_valid = valid[-1]
    x_all[:first_valid] = x_all[first_valid]
    x_all[last_valid + 1:] = x_all[last_valid]

    # Interpolate gaps in the middle
    missing = np.isnan(x_all)
    x_all[missing] = np.interp(
        np.where(missing)[0],
        np.where(~missing)[0],
        x_all[~missing]
    )

    return x_all


# -----------------------------
# Smooth x path
# -----------------------------
def smooth_signal(x, window=11):
    if window <= 1:
        return x.copy()
    if window % 2 == 0:
        window += 1

    pad = window // 2
    x_pad = np.pad(x, (pad, pad), mode="edge")
    kernel = np.ones(window, dtype=np.float32) / window
    x_smooth = np.convolve(x_pad, kernel, mode="valid")
    return x_smooth.astype(np.float32)


# -----------------------------
# Convert center x to crop left
# -----------------------------
def xcenter_to_crop_left(x_center, frame_w, crop_w):
    left = int(round(x_center - crop_w / 2))
    left = max(0, min(left, frame_w - crop_w))
    return left


# -----------------------------
# Main
# -----------------------------
def main():
    # Read video info
    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {VIDEO_PATH}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    video_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    video_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if video_w != FRAME_W or video_h != FRAME_H:
        print(f"Warning: actual video size is {video_w}x{video_h}, "
              f"not {FRAME_W}x{FRAME_H}. Using actual video size.")

    frame_w = video_w
    frame_h = video_h
    crop_w = int(round(frame_h * 9 / 16))
    crop_h = frame_h

    print(f"Video: {frame_w}x{frame_h}, frames={total_frames}, fps={fps}")
    print(f"Crop: {crop_w}x{crop_h}")

    frame_to_x, max_frame_idx = parse_ball_positions(BALL_TXT_PATH)
    print(f"Parsed {len(frame_to_x)} ball detections from text file.")

    # Remove obvious bad jumps
    frame_to_x_clean = reject_outliers(frame_to_x, max_jump=MAX_JUMP)
    print(f"Remaining after outlier rejection: {len(frame_to_x_clean)} detections")

    # Interpolate x for all frames
    x_all = interpolate_all_x(frame_to_x_clean, total_frames)

    # Smooth
    x_smooth = smooth_signal(x_all, window=SMOOTH_WINDOW)

    # Optional extra clamp so crop center stays safely inside
    min_center = crop_w / 2
    max_center = frame_w - crop_w / 2
    x_smooth = np.clip(x_smooth, min_center, max_center)

    # Prepare output writer
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(OUTPUT_PATH, fourcc, fps, (crop_w, crop_h))

    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        x_center = float(x_smooth[frame_idx])
        left = xcenter_to_crop_left(x_center, frame_w, crop_w)
        right = left + crop_w

        crop = frame[:, left:right]

        # Safety check
        if crop.shape[1] != crop_w or crop.shape[0] != crop_h:
            raise RuntimeError(
                f"Bad crop at frame {frame_idx}: got {crop.shape}, "
                f"expected ({crop_h}, {crop_w}, 3)"
            )

        writer.write(crop)
        frame_idx += 1

    cap.release()
    writer.release()
    print(f"Saved output to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()