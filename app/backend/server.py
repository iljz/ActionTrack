"""
Flask server for video ball tracking + 9:16 crop.

Usage:
  # Local YOLO model:
  python app/backend/server.py --model models/train2.pt --class-name ball

  # Roboflow API:
  python app/backend/server.py --api-key YOUR_KEY --model-id basketball-players-fy4c2/25

API:
  POST /process
    - Form data: video file as 'video'
    - Optional query params: every (int), min_confidence (float)
    - Returns: cropped mp4 video
"""

import os
import uuid
import argparse
import cv2
import numpy as np
from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename

app = Flask(__name__)
CORS(app)

# ── Config (set via CLI args) ─────────────────────────────────────────────────
MODEL = None
ROBOFLOW_CLIENT = None
ROBOFLOW_MODEL_ID = None
USE_ROBOFLOW = False
BALL_CLASS_NAME = "ball"
BALL_CLASS_IDX = None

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

# Job storage for downloads
JOBS = {}


# ── Detection ─────────────────────────────────────────────────────────────────

def detect_ball_positions_local(video_path, every_n):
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
    return results


def detect_ball_positions_roboflow(video_path, every_n):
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
    return results


def detect_ball_positions(video_path, every_n):
    if USE_ROBOFLOW:
        return detect_ball_positions_roboflow(video_path, every_n)
    else:
        return detect_ball_positions_local(video_path, every_n)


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


# ── Process video ─────────────────────────────────────────────────────────────

def process_video(input_path, output_path, every_n, min_conf):
    detections = detect_ball_positions(input_path, every_n)

    cap = cv2.VideoCapture(input_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    cw = int(round(fh * 9 / 16))

    frame_to_x = filter_low_confidence(detections, min_conf)
    frame_to_x = reject_outliers(frame_to_x, OUTLIER_MAX_JUMP)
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
        {"frame": f, "x": round(x, 1), "confidence": round(c, 3)}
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
    
    return stats, raw_detection_list, interpolated_trajectory


# ── API Routes ────────────────────────────────────────────────────────────────

@app.route("/process", methods=["POST"])
def process_endpoint():
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    video_file = request.files["video"]
    if video_file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    every_n = request.args.get("every", DEFAULT_EVERY, type=int)
    min_conf = request.args.get("min_confidence", DEFAULT_MIN_CONF, type=float)
    return_stats = request.args.get("stats", "false").lower() == "true"

    job_id = str(uuid.uuid4())[:8]
    input_filename = secure_filename(video_file.filename)
    input_path = os.path.join(UPLOAD_FOLDER, f"{job_id}_{input_filename}")
    output_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_{input_filename}")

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
            return jsonify({
                "stats": stats,
                "detections": raw_detections,
                "trajectory": trajectory,
                "output_url": f"/download/{job_id}/output"
            })
        else:
            return send_file(
                output_path,
                mimetype="video/mp4",
                as_attachment=True,
                download_name=f"cropped_{input_filename}"
            )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/process-with-stats", methods=["POST"])
def process_with_stats_endpoint():
    """Process video and return stats + detection data along with the video."""
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    video_file = request.files["video"]
    if video_file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    every_n = request.args.get("every", DEFAULT_EVERY, type=int)
    min_conf = request.args.get("min_confidence", DEFAULT_MIN_CONF, type=float)

    job_id = str(uuid.uuid4())[:8]
    input_filename = secure_filename(video_file.filename)
    input_path = os.path.join(UPLOAD_FOLDER, f"{job_id}_{input_filename}")
    output_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_{input_filename}")

    video_file.save(input_path)

    try:
        stats, raw_detections, trajectory = process_video(input_path, output_path, every_n, min_conf)
        
        # Store paths for later download
        JOBS[job_id] = {
            "input": input_path,
            "output": output_path,
            "filename": input_filename
        }
        
        return jsonify({
            "job_id": job_id,
            "stats": stats,
            "detections": raw_detections,
            "trajectory": trajectory
        })
    except Exception as e:
        if os.path.exists(input_path):
            os.remove(input_path)
        return jsonify({"error": str(e)}), 500


@app.route("/download/<job_id>/<file_type>", methods=["GET"])
def download_file(job_id, file_type):
    """Download input or output video for a job."""
    if job_id not in JOBS:
        return jsonify({"error": "Job not found"}), 404
    
    job = JOBS[job_id]
    if file_type == "input":
        path = job["input"]
        name = job["filename"]
    elif file_type == "output":
        path = job["output"]
        name = f"cropped_{job['filename']}"
    else:
        return jsonify({"error": "Invalid file type"}), 400
    
    if not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404
    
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
    if USE_ROBOFLOW:
        return jsonify({"status": "ok", "mode": "roboflow", "model_id": ROBOFLOW_MODEL_ID})
    else:
        return jsonify({"status": "ok", "mode": "local", "model": args.model, "class_name": args.class_name})


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Video processing server")
    parser.add_argument("--model", type=str, help="Path to local YOLO .pt model")
    parser.add_argument("--class-name", type=str, default="ball", help="Ball class name (for local model)")
    parser.add_argument("--api-key", type=str, help="Roboflow API key")
    parser.add_argument("--model-id", type=str, default="basketball-players-fy4c2/25", help="Roboflow model ID")
    parser.add_argument("--port", type=int, default=5000, help="Server port")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Server host")
    args = parser.parse_args()

    if args.api_key:
        # Use Roboflow API
        from inference_sdk import InferenceHTTPClient
        USE_ROBOFLOW = True
        ROBOFLOW_MODEL_ID = args.model_id
        ROBOFLOW_CLIENT = InferenceHTTPClient(
            api_url="https://serverless.roboflow.com",
            api_key=args.api_key
        )
        print(f"Using Roboflow API: {ROBOFLOW_MODEL_ID}")
    elif args.model:
        # Use local YOLO model
        from ultralytics import YOLO
        print(f"Loading local model: {args.model}")
        MODEL = YOLO(args.model)

        BALL_CLASS_NAME = args.class_name
        for idx, name in MODEL.names.items():
            if name.lower() == BALL_CLASS_NAME.lower():
                BALL_CLASS_IDX = idx
                break

        if BALL_CLASS_IDX is None:
            print(f"Warning: class '{BALL_CLASS_NAME}' not found. Available: {list(MODEL.names.values())}")
        else:
            print(f"Ball class: {BALL_CLASS_NAME} (index {BALL_CLASS_IDX})")
    else:
        parser.error("Must provide either --model (local) or --api-key (Roboflow)")

    print(f"Starting server on {args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=False)
