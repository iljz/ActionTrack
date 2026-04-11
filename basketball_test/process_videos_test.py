"""
process_videos.py
Runs Roboflow ball detection + 9:16 crop pipeline over all videos in the videos/ directory.
Outputs go to videos_output/ with the same filename.
"""

import os
import re
import cv2
import numpy as np
from inference_sdk import InferenceHTTPClient
import math
from collections import deque

VIDEOS_DIR   = "videos"
OUTPUT_DIR   = "videos_output"
API_KEY      = "aSxe7QWWLrascC5kqox2"
MODEL_ID     = "basketball-players-fy4c2/25"
TEMP_FRAME   = "_temp_frame.jpg"
# Post-Processing Tracking parameters
MAX_ASPECT_RATIO_DEV = 0.35   # Allows aspect ratios between 0.65 and 1.35
MAX_PIXELS_PER_FRAME = 80    # Max Euclidean distance the ball can move in 1 frame
MOMENTUM_WEIGHT      = 0.8    # How strongly to favor the ball's expected trajectory
VELOCITY_HISTORY_K = 4  # Track the average velocity over the last 4 successful frames

INFERENCE_EVERY_N_FRAMES = 1

# Detection filtering
MIN_CONFIDENCE    = 0.50
OUTLIER_MAX_JUMP  = 120
ANCHOR_MEDIAN_WIN = 5
TRACK_SMOOTH_PASS = 2
MAX_STEP          = 42.0


def detect_ball_positions(video_path, client, debug_output_path="videos_output/debug_raw_tracking.mp4"):
    cap = cv2.VideoCapture(video_path)
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    debug_writer = cv2.VideoWriter(debug_output_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (fw, fh))
    
    frame_idx = 0
    results = {}

    last_frame_idx = -1
    last_x, last_y = None, None
    
    # K-Frame/average Velocity History Buffer
    velocity_history = deque(maxlen=VELOCITY_HISTORY_K)
    vx, vy = 0.0, 0.0 

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % INFERENCE_EVERY_N_FRAMES == 0:
            cv2.imwrite(TEMP_FRAME, frame)
            result = client.infer(TEMP_FRAME, model_id=MODEL_ID)
            
            valid_preds = []
            for p in result["predictions"]:
                if p["class"] == "Ball":
                    x, y, w, h = int(p["x"]), int(p["y"]), int(p["width"]), int(p["height"])
                    conf_text = f"{p['confidence']:.2f}"

                    cv2.rectangle(frame, (x - w//2, y - h//2), (x + w//2, y + h//2), (0, 0, 255), 2)
                    (text_width, text_height), baseline = cv2.getTextSize(conf_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
                    text_x, text_y = x - w//2, y - h//2 - 10
                    cv2.rectangle(frame, (text_x, text_y - text_height - 2), (text_x + text_width, text_y + baseline), (0, 0, 0), cv2.FILLED)
                    cv2.putText(frame, conf_text, (text_x, text_y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)

                    if h > 0:
                        aspect_ratio = w / h
                        if (1.0 - MAX_ASPECT_RATIO_DEV) <= aspect_ratio <= (1.0 + MAX_ASPECT_RATIO_DEV):
                            valid_preds.append(p)

            if not valid_preds:
                print(f"  frame {frame_idx}: no ball passed shape filter")
            else:
                best_pred = None
                best_score = float('-inf') 

                if last_x is None:
                    # For the very first frame, just take the highest confidence
                    best_pred = max(valid_preds, key=lambda p: p["confidence"])
                    best_score = best_pred["confidence"]
                else:
                    frames_elapsed = frame_idx - last_frame_idx
                    expected_x = last_x + (vx * frames_elapsed)
                    expected_y = last_y + (vy * frames_elapsed)

                    for p in valid_preds:
                        dist = math.hypot(p["x"] - last_x, p["y"] - last_y)
                        if dist > (MAX_PIXELS_PER_FRAME * frames_elapsed):
                            continue 

                        dist_from_expected = math.hypot(p["x"] - expected_x, p["y"] - expected_y)
                        penalty = (dist_from_expected / (MAX_PIXELS_PER_FRAME * frames_elapsed)) * MOMENTUM_WEIGHT
                        score = p["confidence"] - penalty

                        if score > best_score:
                            best_score = score
                            best_pred = p

                # reject bad scores 
                if best_score != float('-inf') and best_score < 0.20:
                    best_pred = None

                if best_pred:
                    # Update K-Frame Velocity
                    if last_x is not None:
                        frames_elapsed = frame_idx - last_frame_idx
                        current_vx = (best_pred["x"] - last_x) / frames_elapsed
                        current_vy = (best_pred["y"] - last_y) / frames_elapsed
                        
                        velocity_history.append((current_vx, current_vy))
                        
                        # Calculate the average velocity over the history buffer
                        vx = sum(v[0] for v in velocity_history) / len(velocity_history)
                        vy = sum(v[1] for v in velocity_history) / len(velocity_history)
                    
                    last_x, last_y = best_pred["x"], best_pred["y"]
                    last_frame_idx = frame_idx

                    bx, by, bw, bh = int(best_pred["x"]), int(best_pred["y"]), int(best_pred["width"]), int(best_pred["height"])
                    cv2.rectangle(frame, (bx - bw//2, by - bh//2), (bx + bw//2, by + bh//2), (0, 255, 0), 4)
                    cv2.putText(frame, "TRACKED", (bx - bw//2, by + bh//2 + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                    results[frame_idx] = (best_pred["x"], best_pred["confidence"])
                    print(f"  frame {frame_idx}: tracked x={best_pred['x']:.1f} conf={best_pred['confidence']:.3f} | vx={vx:.1f}")
                else:
                    print(f"  frame {frame_idx}: detections rejected by distance/momentum constraints")

        debug_writer.write(frame)
        frame_idx += 1

    cap.release()
    debug_writer.release()
    return results


def filter_low_confidence(detections, min_conf):
    return {f: x for f, (x, c) in detections.items() if c >= min_conf}


def reject_outliers(frame_to_x, max_jump):
    frames = sorted(frame_to_x.keys())
    if len(frames) < 3:
        return dict(frame_to_x)
    keep = set(frames)
    for i in range(1, len(frames) - 1):
        xp, xc, xn = frame_to_x[frames[i-1]], frame_to_x[frames[i]], frame_to_x[frames[i+1]]
        if abs(xc - xp) > max_jump and abs(xc - xn) > max_jump and abs(xp - xn) < max_jump:
            keep.discard(frames[i])
    return {f: frame_to_x[f] for f in frames if f in keep}


def median_smooth_anchors(frame_to_x, window):
    frames = sorted(frame_to_x.keys())
    if not frames:
        return {}
    xs = np.array([frame_to_x[f] for f in frames], dtype=np.float32)
    if window % 2 == 0:
        window += 1
    half = window // 2
    smoothed = [float(np.median(xs[max(0, i-half):min(len(xs), i+half+1)])) for i in range(len(xs))]
    return {f: x for f, x in zip(frames, smoothed)}


def interpolate_all_x(frame_to_x, total_frames):
    x_all = np.full(total_frames, np.nan, dtype=np.float32)
    for f, x in frame_to_x.items():
        if 0 <= f < total_frames:
            x_all[f] = x
    valid = np.where(~np.isnan(x_all))[0]
    if len(valid) == 0:
        raise RuntimeError("No valid ball positions found.")
    x_all[:valid[0]] = x_all[valid[0]]
    x_all[valid[-1]+1:] = x_all[valid[-1]]
    missing = np.isnan(x_all)
    x_all[missing] = np.interp(np.where(missing)[0], np.where(~missing)[0], x_all[~missing])
    return x_all.astype(np.float32)


def triangular_smooth(x, passes):
    kernel = np.array([1, 2, 3, 2, 1], dtype=np.float32)
    kernel /= kernel.sum()
    out = x.copy()
    for _ in range(passes):
        pad = len(kernel) // 2
        out = np.convolve(np.pad(out, (pad, pad), mode="edge"), kernel, mode="valid").astype(np.float32)
    return out


def limit_step_size(x, max_step):
    out = np.zeros_like(x, dtype=np.float32)
    out[0] = x[0]
    for i in range(1, len(x)):
        delta = float(np.clip(x[i] - out[i-1], -max_step, max_step))
        out[i] = out[i-1] + delta
    return out


def crop_and_write(video_path, output_path, x_all):
    cap = cv2.VideoCapture(video_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps   = cap.get(cv2.CAP_PROP_FPS)
    fw    = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh    = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cw    = int(round(fh * 9 / 16))

    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (cw, fh))

    for i in range(total):
        ok, frame = cap.read()
        if not ok:
            break
        left = int(round(float(x_all[i]) - cw / 2))
        left = max(0, min(left, fw - cw))
        writer.write(frame[:, left:left+cw])

    cap.release()
    writer.release()


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    client = InferenceHTTPClient(api_url="https://serverless.roboflow.com", api_key=API_KEY)

    video_files = sorted([
        f for f in os.listdir(VIDEOS_DIR)
        if f.lower().endswith((".mp4", ".mov", ".avi"))
    ])

    print(f"Found {len(video_files)} videos.\n")

    for filename in video_files:
        video_path  = os.path.join(VIDEOS_DIR, filename)
        output_path = os.path.join(OUTPUT_DIR, filename)

        print(f"=== Processing: {filename} ===")

        # detect ball
        detections = detect_ball_positions(video_path, client)

        # filter + smooth
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        cw = int(round(fh * 9 / 16))

        frame_to_x = filter_low_confidence(detections, MIN_CONFIDENCE)
        frame_to_x = reject_outliers(frame_to_x, OUTLIER_MAX_JUMP)
        frame_to_x = median_smooth_anchors(frame_to_x, ANCHOR_MEDIAN_WIN)

        if not frame_to_x:
            print(f"  No ball detections — falling back to center crop.\n")
            frame_to_x = {0: fw / 2}

        x_all = interpolate_all_x(frame_to_x, total_frames)
        x_all = triangular_smooth(x_all, TRACK_SMOOTH_PASS)
        x_all = limit_step_size(x_all, MAX_STEP)
        x_all = np.clip(x_all, cw / 2, fw - cw / 2)

        # crop and save
        crop_and_write(video_path, output_path, x_all)
        print(f"  Saved -> {output_path}\n")

    if os.path.exists(TEMP_FRAME):
        os.remove(TEMP_FRAME)

    print("All done.")


if __name__ == "__main__":
    main()
