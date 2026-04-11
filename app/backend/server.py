"""
Flask server for video ball tracking + 9:16 crop.

Configuration is loaded from environment variables (see .env).
CLI args still work as overrides for backward compatibility.

Env vars:
  DETECTION_MODE    - "local" or "roboflow" (required)
  MODEL_PATH        - Path to YOLO .pt file (required when mode=local)
  BALL_CLASS_NAME   - Class name in the YOLO model (default: "basketball")
  FOOTBALL_MODEL_PATH - Path to football YOLO .pt file (player+ball detection)
  ROBOFLOW_API_KEY  - Roboflow API key (required when mode=roboflow)
  ROBOFLOW_MODEL_ID - Roboflow model ID (default: "basketball-players-fy4c2/25")
  SERVER_HOST       - Bind host (default: "0.0.0.0")
  SERVER_PORT       - Bind port (default: 5001)
  LOG_LEVEL         - Logging level (default: "DEBUG")

API:
  POST /process-with-stats
    - Form data: video file as 'video'
    - Form data: sport (basketball or football)
    - Optional form data: every_n (int), min_conf (float)
    - Returns: JSON with job_id, stats, detections, trajectory

Football tracking:
  Uses BotSORT for persistent player IDs. Ball carrier = nearest player to
  the detected ball. When no ball is found, the carrier persists via track ID.
  If no ball is ever detected, falls back to tracking a random player.
"""

import os
import uuid
import random
import argparse
import time
import logging
import cv2
import numpy as np
import math
<<<<<<< HEAD
from collections import deque, defaultdict
=======
from collections import deque, Counter
>>>>>>> 5159ddf362130d126effda4ddf9ef24c882b876c
from flask import Flask, request, send_file, jsonify, g
from flask_cors import CORS
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

# ── Load .env ─────────────────────────────────────────────────────────────────
# Looks for .env in the same directory as server.py, then cwd
_server_dir = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_server_dir, ".env"))

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "DEBUG").upper(), logging.DEBUG),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("balltracker")

app = Flask(__name__)
CORS(app)

# ── Config ────────────────────────────────────────────────────────────────────
MODEL = None
FOOTBALL_MODEL = None
ROBOFLOW_CLIENT = None
ROBOFLOW_MODEL_ID = None
BALL_CLASS_NAME = os.getenv("BALL_CLASS_NAME", "basketball")
BALL_CLASS_IDX = None

# Which backends are loaded (populated at startup)
AVAILABLE_MODES = []  # subset of ["local", "roboflow"]
DEFAULT_MODE = None

# Football carrier tracking constants
FOOTBALL_MAX_BALL_PLAYER_DIST = 150   # max px to assign ball to a player
FOOTBALL_CARRIER_PERSIST_FRAMES = 90  # persist carrier when ball not visible
FOOTBALL_FALLBACK_TRACK_FRAMES = 60   # how long to follow a random player fallback

# Storage folders
UPLOAD_FOLDER = "app/backend/storage/uploads"
OUTPUT_FOLDER = "app/backend/storage/outputs"
TEMP_FRAME = "app/backend/storage/_temp_frame.jpg"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Defaults
DEFAULT_EVERY = 3
DEFAULT_MIN_CONF = 0.50
OUTLIER_MAX_JUMP = 120
ANCHOR_MEDIAN_WIN = 5
TRACK_SMOOTH_PASS = 2
MAX_STEP = 42.0

# Basketball-specific tracking parameters (velocity & inertia)
MAX_ASPECT_RATIO_DEV = 0.35   # Aspect ratios between 0.65 and 1.35
MAX_PIXELS_PER_FRAME = 80     # Max Euclidean distance ball can move in 1 frame
MOMENTUM_WEIGHT = 0.8          # How strongly to favor expected trajectory
VELOCITY_HISTORY_K = 4         # Track average velocity over last 4 successful frames

# Job storage for downloads
JOBS = {}


# ── Request logging middleware ────────────────────────────────────────────────

@app.before_request
def log_request_start():
    g.start_time = time.time()
    log.info("→ %s %s", request.method, request.path)
    if request.content_type and "multipart" in request.content_type:
        log.debug("  Content-Type: multipart/form-data (file upload)")
    elif request.content_type:
        log.debug("  Content-Type: %s", request.content_type)


@app.after_request
def log_request_end(response):
    elapsed = (time.time() - getattr(g, "start_time", time.time())) * 1000
    log.info("← %s %s → %s (%.0fms)", request.method, request.path, response.status_code, elapsed)
    return response

def classify_frame_by_color(frame):
    """Checks HSV color space to determine if a frame is football or basketball."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    # Green turf (Football)
    lower_green = np.array([35, 40, 40])
    upper_green = np.array([85, 255, 255])
    
    # Brown/Orange wood (Basketball)
    lower_wood = np.array([10, 50, 50])
    upper_wood = np.array([25, 255, 255])
    
    green_mask = cv2.inRange(hsv, lower_green, upper_green)
    wood_mask = cv2.inRange(hsv, lower_wood, upper_wood)
    
    green_pixels = cv2.countNonZero(green_mask)
    wood_pixels = cv2.countNonZero(wood_mask)
    
    if green_pixels > wood_pixels:
        return 'football'
    elif wood_pixels > green_pixels:
        return 'basketball'
    else:
        return 'unknown'
    
# Sport classification

def classify_video_sport(video_path, num_samples=5):
    """Samples frames from a video and returns the majority vote sport."""
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    if total_frames == 0:
        return 'basketball' # Safe fallback

    step = total_frames // (num_samples + 1)
    frame_indices = [step * i for i in range(1, num_samples + 1)]
    predictions = []

    for frame_idx in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        if not ret:
            continue
        predictions.append(classify_frame_by_color(frame))

    cap.release()

    # Filter out unknowns and take majority vote
    valid_preds = [p for p in predictions if p in ['football', 'basketball']]
    if valid_preds:
        vote_counts = Counter(valid_preds)
        return vote_counts.most_common(1)[0][0]
        
    return 'basketball' # Safe fallback

# ── Detection ─────────────────────────────────────────────────────────────────

def detect_ball_positions_local(video_path, every_n):
    log.info("detect_ball_positions_local: video=%s every_n=%d", video_path, every_n)
    cap = cv2.VideoCapture(video_path)
    frame_idx = 0
    results = {}

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % every_n == 0:
            preds = MODEL(frame, verbose=False)[0]
            boxes = preds.boxes

            ball_detections = []
            for i in range(len(boxes)):
                cls = int(boxes.cls[i])
                if cls == BALL_CLASS_IDX:
                    conf = float(boxes.conf[i])
                    x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy()
                    cx = (x1 + x2) / 2
                    ball_detections.append((cx, conf))

            if ball_detections:
                best = max(ball_detections, key=lambda p: p[1])
                results[frame_idx] = best

        frame_idx += 1

    cap.release()
    log.info("detect_ball_positions_local: scanned %d frames, %d detections", frame_idx, len(results))
    return results


def detect_ball_positions_roboflow(video_path, every_n):
    log.info("detect_ball_positions_roboflow: video=%s every_n=%d", video_path, every_n)
    cap = cv2.VideoCapture(video_path)
    frame_idx = 0
    results = {}

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % every_n == 0:
            cv2.imwrite(TEMP_FRAME, frame)
            result = ROBOFLOW_CLIENT.infer(TEMP_FRAME, model_id=ROBOFLOW_MODEL_ID)
            ball_preds = [p for p in result["predictions"] if p["class"] == "Ball"]

            if ball_preds:
                best = max(ball_preds, key=lambda p: p["confidence"])
                results[frame_idx] = (best["x"], best["confidence"])

        frame_idx += 1

    cap.release()
    log.info("detect_ball_positions_roboflow: scanned %d frames, %d detections", frame_idx, len(results))
    return results


def detect_ball_positions_basketball_roboflow(video_path, every_n):
    """Basketball detection with velocity and inertia tracking for Roboflow."""
    log.info("detect_ball_positions_basketball_roboflow: video=%s every_n=%d", video_path, every_n)
    cap = cv2.VideoCapture(video_path)
    frame_idx = 0
    results = {}

    last_frame_idx = -1
    last_x, last_y = None, None

    # Velocity history buffer for momentum tracking
    velocity_history = deque(maxlen=VELOCITY_HISTORY_K)
    vx, vy = 0.0, 0.0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % every_n == 0:
            cv2.imwrite(TEMP_FRAME, frame)
            result = ROBOFLOW_CLIENT.infer(TEMP_FRAME, model_id=ROBOFLOW_MODEL_ID)

            # Filter by aspect ratio (basketball shape)
            valid_preds = []
            for p in result["predictions"]:
                if p["class"] == "Ball":
                    w, h = p.get("width", 0), p.get("height", 0)
                    if h > 0:
                        aspect_ratio = w / h
                        if (1.0 - MAX_ASPECT_RATIO_DEV) <= aspect_ratio <= (1.0 + MAX_ASPECT_RATIO_DEV):
                            valid_preds.append(p)

            if not valid_preds:
                print(f"  Frame {frame_idx}: no ball passed shape filter")
            else:
                best_pred = None
                best_score = float('-inf')

                if last_x is None:
                    # First frame: take highest confidence
                    best_pred = max(valid_preds, key=lambda p: p["confidence"])
                else:
                    # Use velocity and inertia to select best detection
                    frames_elapsed = frame_idx - last_frame_idx
                    expected_x = last_x + (vx * frames_elapsed)
                    expected_y = last_y + (vy * frames_elapsed)

                    for p in valid_preds:
                        # Distance-based filtering
                        dist = math.hypot(p["x"] - last_x, p["y"] - last_y)
                        if dist > (MAX_PIXELS_PER_FRAME * frames_elapsed):
                            continue

                        # Score based on confidence and momentum
                        dist_from_expected = math.hypot(p["x"] - expected_x, p["y"] - expected_y)
                        penalty = (dist_from_expected / (MAX_PIXELS_PER_FRAME * frames_elapsed)) * MOMENTUM_WEIGHT
                        score = p["confidence"] - penalty

                        if score > best_score:
                            best_score = score
                            best_pred = p

                # Reject very low scores
                if best_score != float('-inf') and best_score < 0.20:
                    best_pred = None

                if best_pred:
                    # Update velocity history
                    if last_x is not None:
                        frames_elapsed = frame_idx - last_frame_idx
                        current_vx = (best_pred["x"] - last_x) / frames_elapsed
                        current_vy = (best_pred["y"] - last_y) / frames_elapsed

                        velocity_history.append((current_vx, current_vy))

                        # Calculate average velocity
                        vx = sum(v[0] for v in velocity_history) / len(velocity_history)
                        vy = sum(v[1] for v in velocity_history) / len(velocity_history)

                    last_x, last_y = best_pred["x"], best_pred["y"]
                    last_frame_idx = frame_idx
                    results[frame_idx] = (best_pred["x"], best_pred["confidence"])

        frame_idx += 1

    cap.release()
    log.info("detect_ball_positions_basketball_roboflow: scanned %d frames, %d detections", frame_idx, len(results))
    return results


def detect_ball_positions(video_path, every_n, sport='basketball', detection_mode=None):
    """Dispatch to appropriate detection method based on sport and detection_mode."""
    mode = detection_mode or DEFAULT_MODE
    use_roboflow = (mode == "roboflow")
    log.info("detect_ball_positions: sport=%s, mode=%s", sport, mode)
    if sport == 'basketball':
        if use_roboflow:
            return detect_ball_positions_basketball_roboflow(video_path, every_n)
        else:
            return detect_ball_positions_local(video_path, every_n)
    elif sport == 'football':
        # Placeholder for football tracking
        return detect_ball_positions_football_placeholder(video_path, every_n)
    else:
        # Default to basic tracking
        if use_roboflow:
            return detect_ball_positions_roboflow(video_path, every_n)
        else:
            return detect_ball_positions_local(video_path, every_n)


def detect_ball_positions_football_placeholder(video_path, every_n):
    """
    Football carrier tracking with ball-carrier anchor + random-player fallback.

    Pipeline:
      1. YOLO detection (players + ball) via model.track() with BotSORT
      2. Ball carrier = nearest player to ball when ball is detected (anchor)
      3. Carrier persists through track ID when ball is not visible
      4. FALLBACK: if no ball is ever found after a window, pick a random
         tracked player and follow them instead

    Returns dict[frame_idx] -> (x_center, confidence) for the crop pipeline.
    """
    if FOOTBALL_MODEL is None:
        log.warning("Football model not loaded — returning empty detections")
        return {}

    log.info("detect_ball_positions_football: video=%s every_n=%d", video_path, every_n)

    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()

    cap = cv2.VideoCapture(video_path)
    results = {}                          # frame -> (x, conf)
    track_history = defaultdict(list)     # track_id -> [(frame, cx, cy)]
    carrier_id = None                     # current ball carrier track ID
    carrier_frame = -999                  # frame when carrier was last anchored
    fallback_id = None                    # random player fallback track ID
    fallback_frame = -999                 # when fallback was assigned
    total_ball_dets = 0
    frame_idx = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % every_n == 0:
            track_results = FOOTBALL_MODEL.track(
                frame, persist=True, tracker="botsort.yaml",
                conf=0.25, verbose=False,
            )
            result = track_results[0]
            boxes = result.boxes

            players = []
            balls = []

            if boxes is not None and len(boxes) > 0:
                for i in range(len(boxes)):
                    cls_id = int(boxes.cls[i])
                    cls_name = FOOTBALL_MODEL.names[cls_id]
                    conf = float(boxes.conf[i])
                    x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy().tolist()
                    track_id = int(boxes.id[i]) if boxes.id is not None else None

                    det = {
                        "class": cls_name, "conf": conf,
                        "bbox": [x1, y1, x2, y2], "track_id": track_id,
                    }
                    if cls_name.lower() == "player":
                        players.append(det)
                        if track_id is not None:
                            cx = (x1 + x2) / 2
                            cy = (y1 + y2) / 2
                            track_history[track_id].append((frame_idx, cx, cy))
                    elif cls_name.lower() == "ball":
                        balls.append(det)

            # ── Ball carrier logic ────────────────────────────────────────
            if balls and players:
                best_ball = max(balls, key=lambda b: b["conf"])
                bx = (best_ball["bbox"][0] + best_ball["bbox"][2]) / 2
                by = (best_ball["bbox"][1] + best_ball["bbox"][3]) / 2
                total_ball_dets += 1

                nearest_dist = float("inf")
                nearest_player = None
                for p in players:
                    if p["track_id"] is None:
                        continue
                    px = (p["bbox"][0] + p["bbox"][2]) / 2
                    py = p["bbox"][3]  # bottom-center (feet)
                    d = math.hypot(bx - px, by - py)
                    if d < nearest_dist:
                        nearest_dist = d
                        nearest_player = p

                if nearest_player and nearest_dist <= FOOTBALL_MAX_BALL_PLAYER_DIST:
                    carrier_id = nearest_player["track_id"]
                    carrier_frame = frame_idx
                    fallback_id = None  # clear fallback when we have a real anchor

                # Record ball x position as the anchor
                results[frame_idx] = (bx, best_ball["conf"])

            elif carrier_id is not None:
                # No ball visible — follow the carrier by track ID
                frames_since = frame_idx - carrier_frame
                if frames_since <= FOOTBALL_CARRIER_PERSIST_FRAMES:
                    # Find carrier in current players
                    for p in players:
                        if p["track_id"] == carrier_id:
                            cx = (p["bbox"][0] + p["bbox"][2]) / 2
                            results[frame_idx] = (cx, 0.5)  # synthetic conf
                            break
                else:
                    carrier_id = None  # expired

            # ── Fallback: no ball AND no carrier — pick a random player ───
            if frame_idx not in results and players:
                tracked_players = [p for p in players if p["track_id"] is not None]
                if tracked_players:
                    # Reuse existing fallback if still visible
                    if fallback_id is not None and (frame_idx - fallback_frame) <= FOOTBALL_FALLBACK_TRACK_FRAMES:
                        for p in tracked_players:
                            if p["track_id"] == fallback_id:
                                cx = (p["bbox"][0] + p["bbox"][2]) / 2
                                results[frame_idx] = (cx, 0.3)
                                break
                        else:
                            fallback_id = None  # lost track

                    # Assign new fallback if needed
                    if fallback_id is None and tracked_players:
                        pick = random.choice(tracked_players)
                        fallback_id = pick["track_id"]
                        fallback_frame = frame_idx
                        cx = (pick["bbox"][0] + pick["bbox"][2]) / 2
                        results[frame_idx] = (cx, 0.3)

        frame_idx += 1
        if frame_idx % 100 == 0:
            log.debug("  football tracking frame %d/%d", frame_idx, total_frames)

    cap.release()
    log.info("detect_ball_positions_football: %d frames, %d ball dets, %d anchor points",
             total_frames, total_ball_dets, len(results))
    return results


# ── Filtering & smoothing ─────────────────────────────────────────────────────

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
        return None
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


# ── Crop & write ─────────────────────────────────────────────────────────────

def crop_and_write(video_path, output_path, x_all):
    cap = cv2.VideoCapture(video_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cw = int(round(fh * 9 / 16))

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

    for i in range(total):
        ok, frame = cap.read()
        if not ok:
            break
        left = int(round(float(x_all[i]) - cw / 2))
        left = max(0, min(left, fw - cw))
        writer.write(frame[:, left:left+cw])

    cap.release()
    writer.release()


# ── Process video ─────────────────────────────────────────────────────────────

def process_video(input_path, output_path, every_n, min_conf, sport='basketball', detection_mode=None):
    log.info("process_video: input=%s sport=%s every_n=%d min_conf=%.2f mode=%s", input_path, sport, every_n, min_conf, detection_mode)
    t0 = time.time()

    detections = detect_ball_positions(input_path, every_n, sport, detection_mode=detection_mode)
    log.debug("Raw detections: %d", len(detections))

    cap = cv2.VideoCapture(input_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    cw = int(round(fh * 9 / 16))

    frame_to_x = filter_low_confidence(detections, min_conf)
    log.debug("After confidence filter (>=%.2f): %d anchors", min_conf, len(frame_to_x))
    frame_to_x = reject_outliers(frame_to_x, OUTLIER_MAX_JUMP)
    log.debug("After outlier rejection: %d anchors", len(frame_to_x))
    frame_to_x = median_smooth_anchors(frame_to_x, ANCHOR_MEDIAN_WIN)

    if not frame_to_x:
        frame_to_x = {0: fw / 2}

    x_all = interpolate_all_x(frame_to_x, total_frames)
    if x_all is None:
        x_all = np.full(total_frames, fw / 2, dtype=np.float32)

    x_all = triangular_smooth(x_all, TRACK_SMOOTH_PASS)
    x_all = limit_step_size(x_all, MAX_STEP)
    x_all = np.clip(x_all, cw / 2, fw - cw / 2)

    crop_and_write(input_path, output_path, x_all)

    frames_sampled = total_frames // every_n + 1
    
    # Format raw detections for response
    raw_detection_list = [
        {"frame": int(f), "x": round(float(x), 1), "confidence": round(float(c), 3)}
        for f, (x, c) in sorted(detections.items())
    ]
    
    # Include the full interpolated trajectory (sampled to reduce payload size)
    # Sample every frame for short videos, or every few frames for long ones
    sample_rate = max(1, total_frames // 500)  # Max ~500 points
    interpolated_trajectory = [
        {"frame": i, "x": round(float(x_all[i]), 1)}
        for i in range(0, total_frames, sample_rate)
    ]
    # Always include the last frame
    if (total_frames - 1) % sample_rate != 0:
        interpolated_trajectory.append({
            "frame": total_frames - 1, 
            "x": round(float(x_all[total_frames - 1]), 1)
        })
    
    stats = {
        "total_frames": total_frames,
        "frames_sampled": frames_sampled,
        "detections_count": len(detections),
        "detection_rate": round(len(detections) / frames_sampled * 100, 1) if frames_sampled else 0,
        "video_width": fw,
        "video_height": fh,
        "crop_width": cw,
        "fps": fps
    }

    elapsed = time.time() - t0
    log.info("process_video complete in %.1fs — %d detections, %d frames, %.1f%% rate",
             elapsed, len(detections), total_frames, stats["detection_rate"])
    
    return stats, raw_detection_list, interpolated_trajectory


# ── API Routes ────────────────────────────────────────────────────────────────

@app.route("/process", methods=["POST"])
def process_endpoint():
    if "video" not in request.files:
        log.warning("No video file in request")
        return jsonify({"error": "No video file provided"}), 400

    video_file = request.files["video"]
    if video_file.filename == "":
        log.warning("Empty filename in upload")
        return jsonify({"error": "Empty filename"}), 400

    every_n = request.args.get("every", DEFAULT_EVERY, type=int)
    min_conf = request.args.get("min_confidence", DEFAULT_MIN_CONF, type=float)
    return_stats = request.args.get("stats", "false").lower() == "true"

    job_id = str(uuid.uuid4())[:8]
    input_filename = secure_filename(video_file.filename)
    input_path = os.path.join(UPLOAD_FOLDER, f"{job_id}_{input_filename}")
    output_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_{input_filename}")

    log.info("Job %s: /process upload=%s every_n=%d min_conf=%.2f stats=%s",
             job_id, input_filename, every_n, min_conf, return_stats)
    video_file.save(input_path)

    try:
        stats, raw_detections, trajectory = process_video(input_path, output_path, every_n, min_conf)
        
        # Store job info
        JOBS[job_id] = {
            "input": input_path,
            "output": output_path,
            "filename": input_filename
        }
        
        if return_stats:
            log.info("Job %s: returning stats JSON", job_id)
            return jsonify({
                "stats": stats,
                "detections": raw_detections,
                "trajectory": trajectory,
                "output_url": f"/download/{job_id}/output"
            })
        else:
            log.info("Job %s: returning video file", job_id)
            return send_file(
                output_path,
                mimetype="video/mp4",
                as_attachment=True,
                download_name=f"cropped_{input_filename}"
            )
    except Exception as e:
        log.exception("Job %s: processing failed", job_id)
        return jsonify({"error": str(e)}), 500


@app.route("/process-with-stats", methods=["POST"])
def process_with_stats_endpoint():
    """Process video and return stats + detection data along with the video."""
    if "video" not in request.files:
        log.warning("No video file in request")
        return jsonify({"error": "No video file provided"}), 400

    video_file = request.files["video"]
    if video_file.filename == "":
        log.warning("Empty filename in upload")
        return jsonify({"error": "Empty filename"}), 400

    # Get parameters from form data
    every_n = int(request.form.get("every_n", DEFAULT_EVERY))
    min_conf = float(request.form.get("min_conf", DEFAULT_MIN_CONF))
    sport = request.form.get("sport", "basketball")  # basketball or football
    detection_mode = request.form.get("detection_mode", DEFAULT_MODE)

    # Validate sport parameter
    if sport not in ['basketball', 'football']:
        log.warning("Invalid sport parameter: %s", sport)
        return jsonify({"error": "Invalid sport. Must be 'basketball' or 'football'"}), 400

    # Validate detection_mode is available
    if detection_mode not in AVAILABLE_MODES:
        log.warning("Requested detection_mode '%s' not available (loaded: %s)", detection_mode, AVAILABLE_MODES)
        return jsonify({"error": f"Detection mode '{detection_mode}' is not available. Loaded: {AVAILABLE_MODES}"}), 400

    job_id = str(uuid.uuid4())[:8]
    input_filename = secure_filename(video_file.filename)
    input_path = os.path.join(UPLOAD_FOLDER, f"{job_id}_{input_filename}")
    output_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_{input_filename}")

    log.info("Job %s: saving upload %s (requested sport=%s, every_n=%d, min_conf=%.2f)",
             job_id, input_filename, sport, every_n, min_conf)
    video_file.save(input_path)
    
    # --- NEW: Auto-Classify the Sport ---
    if sport == "auto":
        log.info("Job %s: Auto-classifying sport...", job_id)
        sport = classify_video_sport(input_path)
        log.info("Job %s: Classified as %s", job_id, sport.upper())
    # ------------------------------------

    # Validate sport parameter
    if sport not in ['basketball', 'football']:
        log.warning("Invalid sport parameter: %s", sport)
        return jsonify({"error": "Invalid sport. Must be 'basketball' or 'football'"}), 400

    file_size_mb = os.path.getsize(input_path) / (1024 * 1024)
    log.debug("Job %s: saved %.1f MB to %s", job_id, file_size_mb, input_path)

    try:
        stats, raw_detections, trajectory = process_video(input_path, output_path, every_n, min_conf, sport, detection_mode=detection_mode)

        # Store paths for later download
        JOBS[job_id] = {
            "input": input_path,
            "output": output_path,
            "filename": input_filename,
            "sport": sport
        }

        log.info("Job %s: complete — %d detections, returning stats", job_id, len(raw_detections))
        return jsonify({
            "job_id": job_id,
            "stats": stats,
            "detections": raw_detections,
            "trajectory": trajectory,
            "sport": sport
        })
    except Exception as e:
        log.exception("Job %s: processing failed", job_id)
        if os.path.exists(input_path):
            os.remove(input_path)
        return jsonify({"error": str(e)}), 500


@app.route("/download/<job_id>/<file_type>", methods=["GET"])
def download_file(job_id, file_type):
    """Download input or output video for a job."""
    if job_id not in JOBS:
        log.warning("Download request for unknown job: %s", job_id)
        return jsonify({"error": "Job not found"}), 404
    
    job = JOBS[job_id]
    if file_type == "input":
        path = job["input"]
        name = job["filename"]
    elif file_type == "output":
        path = job["output"]
        name = f"cropped_{job['filename']}"
    else:
        log.warning("Invalid file_type: %s", file_type)
        return jsonify({"error": "Invalid file type"}), 400
    
    if not os.path.exists(path):
        log.error("File not found on disk: %s", path)
        return jsonify({"error": "File not found"}), 404
    
    log.debug("Serving %s for job %s: %s", file_type, job_id, path)
    return send_file(path, mimetype="video/mp4")


@app.route("/videos", methods=["GET"])
def list_videos():
    """List all stored videos (uploads and outputs)."""
    uploads = []
    outputs = []
    
    for f in os.listdir(UPLOAD_FOLDER):
        if f.endswith(('.mp4', '.mov', '.avi')):
            path = os.path.join(UPLOAD_FOLDER, f)
            uploads.append({
                "filename": f,
                "size": os.path.getsize(path),
                "url": f"/videos/uploads/{f}"
            })
    
    for f in os.listdir(OUTPUT_FOLDER):
        if f.endswith(('.mp4', '.mov', '.avi')):
            path = os.path.join(OUTPUT_FOLDER, f)
            outputs.append({
                "filename": f,
                "size": os.path.getsize(path),
                "url": f"/videos/outputs/{f}"
            })
    
    return jsonify({
        "uploads": uploads,
        "outputs": outputs
    })


@app.route("/videos/uploads/<filename>", methods=["GET"])
def serve_upload(filename):
    """Serve a video from the uploads folder."""
    path = os.path.join(UPLOAD_FOLDER, secure_filename(filename))
    if not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404
    return send_file(path, mimetype="video/mp4")


@app.route("/videos/outputs/<filename>", methods=["GET"])
def serve_output(filename):
    """Serve a video from the outputs folder."""
    path = os.path.join(OUTPUT_FOLDER, secure_filename(filename))
    if not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404
    return send_file(path, mimetype="video/mp4")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "available_modes": AVAILABLE_MODES,
        "default_mode": DEFAULT_MODE,
    })


@app.route("/config", methods=["GET"])
def get_config():
    """Return available detection modes so the frontend can show/lock the toggle."""
    return jsonify({
        "available_modes": AVAILABLE_MODES,
        "default_mode": DEFAULT_MODE,
    })


# ── Model initialization ──────────────────────────────────────────────────────

def init_models():
    """
    Load every detection backend that has valid config.
    At least one of local or roboflow must be configured.
    Also loads the football model if FOOTBALL_MODEL_PATH is set.
    """
    global MODEL, FOOTBALL_MODEL, ROBOFLOW_CLIENT, ROBOFLOW_MODEL_ID
    global BALL_CLASS_NAME, BALL_CLASS_IDX
    global AVAILABLE_MODES, DEFAULT_MODE

    model_path = os.getenv("MODEL_PATH", "")
    football_model_path = os.getenv("FOOTBALL_MODEL_PATH", "")
    class_name = os.getenv("BALL_CLASS_NAME", "basketball")
    api_key = os.getenv("ROBOFLOW_API_KEY", "")
    model_id = os.getenv("ROBOFLOW_MODEL_ID", "basketball-players-fy4c2/25")

    BALL_CLASS_NAME = class_name
    AVAILABLE_MODES = []

    # ── Try loading local YOLO model (basketball) ─────────────────────────
    if model_path:
        if not os.path.isfile(model_path):
            log.warning("MODEL_PATH set to '%s' but file not found — skipping local model", model_path)
        else:
            try:
                from ultralytics import YOLO
                log.info("Loading local YOLO model: %s", model_path)
                MODEL = YOLO(model_path)

                for idx, name in MODEL.names.items():
                    if name.lower() == BALL_CLASS_NAME.lower():
                        BALL_CLASS_IDX = idx
                        break

                if BALL_CLASS_IDX is None:
                    log.warning("Class '%s' not found in model. Available: %s",
                                BALL_CLASS_NAME, list(MODEL.names.values()))
                else:
                    log.info("Ball class: %s (index %d)", BALL_CLASS_NAME, BALL_CLASS_IDX)

                AVAILABLE_MODES.append("local")
            except Exception as e:
                log.error("Failed to load local model: %s", e)

    # ── Try loading football YOLO model ───────────────────────────────────
    if football_model_path:
        if not os.path.isfile(football_model_path):
            log.warning("FOOTBALL_MODEL_PATH set to '%s' but file not found — skipping", football_model_path)
        else:
            try:
                from ultralytics import YOLO
                log.info("Loading football YOLO model: %s", football_model_path)
                FOOTBALL_MODEL = YOLO(football_model_path)
                log.info("Football model classes: %s", FOOTBALL_MODEL.names)
            except Exception as e:
                log.error("Failed to load football model: %s", e)

    # ── Try loading Roboflow client ───────────────────────────────────────
    if api_key:
        try:
            from inference_sdk import InferenceHTTPClient
            ROBOFLOW_MODEL_ID = model_id
            ROBOFLOW_CLIENT = InferenceHTTPClient(
                api_url="https://serverless.roboflow.com",
                api_key=api_key,
            )
            AVAILABLE_MODES.append("roboflow")
            log.info("Roboflow client ready (model_id=%s)", ROBOFLOW_MODEL_ID)
        except Exception as e:
            log.error("Failed to init Roboflow client: %s", e)

    # ── Validate at least one is loaded ───────────────────────────────────
    if not AVAILABLE_MODES and FOOTBALL_MODEL is None:
        raise RuntimeError(
            "No detection backend available. "
            "Set MODEL_PATH for local YOLO, ROBOFLOW_API_KEY for cloud inference, "
            "and/or FOOTBALL_MODEL_PATH for football in your .env"
        )

    # Default to whichever is available (prefer local if both)
    if AVAILABLE_MODES:
        DEFAULT_MODE = AVAILABLE_MODES[0]
    else:
        DEFAULT_MODE = "local"  # football-only mode
        AVAILABLE_MODES.append("local")
    log.info("Available detection modes: %s (default: %s)", AVAILABLE_MODES, DEFAULT_MODE)
    if FOOTBALL_MODEL is not None:
        log.info("Football model: loaded ✓")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Video processing server. Config is read from env vars / .env."
    )
    parser.add_argument("--port", type=int, help="Server port")
    parser.add_argument("--host", type=str, help="Server host")
    args = parser.parse_args()

    init_models()

    host = args.host or os.getenv("SERVER_HOST", "0.0.0.0")
    port = args.port or int(os.getenv("SERVER_PORT", "5001"))

    log.info("Starting server on %s:%d", host, port)
    app.run(host=host, port=port, debug=True)
