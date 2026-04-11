"""
Football detection test script.
Loads football_test/best.pt and runs inference over all videos in football_test/videos/.
Saves per-frame metrics, coordinates, and sample images.

Usage:
    python football_test/run_test.py
    python football_test/run_test.py --every 3 --conf 0.25
"""

import os
import json
import cv2
import argparse
import numpy as np
from datetime import datetime
from ultralytics import YOLO

VIDEOS_DIR = "football_test/videos"
OUTPUT_DIR = "football_test/test_results"
SAMPLES_DIR = os.path.join(OUTPUT_DIR, "samples")
MODEL_PATH = "football_test/best.pt"


def run_test(model_path, videos_dir, output_dir, every_n=1, min_conf=0.25):
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(os.path.join(output_dir, "samples"), exist_ok=True)

    model = YOLO(model_path)
    class_names = model.names
    print(f"Model classes: {class_names}")

    video_files = sorted([
        f for f in os.listdir(videos_dir)
        if f.lower().endswith((".mp4", ".mov", ".avi"))
    ])
    print(f"Found {len(video_files)} videos\n")

    all_results = {
        "run_timestamp": datetime.now().isoformat(),
        "model_path": model_path,
        "class_names": {str(k): v for k, v in class_names.items()},
        "config": {
            "inference_every_n": every_n,
            "min_confidence": min_conf,
        },
        "videos": [],
    }

    for vid_idx, filename in enumerate(video_files):
        video_path = os.path.join(videos_dir, filename)
        print(f"[{vid_idx+1}/{len(video_files)}] {filename}")

        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        frame_detections = []
        all_confidences = []
        frames_with_detections = 0
        frames_sampled = 0
        sample_saved = False
        vid_sample_dir = os.path.join(output_dir, "samples", filename.replace(".mp4", ""))
        os.makedirs(vid_sample_dir, exist_ok=True)

        # Save samples at: first detection, mid detection, last detection
        sample_frames_to_save = set()
        # We'll collect all detections first, then pick sample frames
        temp_detection_frames = []

        frame_idx = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_idx % every_n == 0:
                frames_sampled += 1
                preds = model(frame, verbose=False)[0]
                boxes = preds.boxes

                frame_dets = []
                for i in range(len(boxes)):
                    cls_id = int(boxes.cls[i])
                    conf = float(boxes.conf[i])
                    x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy().tolist()
                    cx = (x1 + x2) / 2
                    cy = (y1 + y2) / 2
                    w = x2 - x1
                    h = y2 - y1

                    frame_dets.append({
                        "class_id": cls_id,
                        "class_name": class_names[cls_id],
                        "confidence": round(conf, 4),
                        "bbox": {
                            "x1": round(x1, 1),
                            "y1": round(y1, 1),
                            "x2": round(x2, 1),
                            "y2": round(y2, 1),
                        },
                        "center": {"x": round(cx, 1), "y": round(cy, 1)},
                        "size": {"w": round(w, 1), "h": round(h, 1)},
                    })

                if frame_dets:
                    frames_with_detections += 1
                    all_confidences.extend([d["confidence"] for d in frame_dets])
                    temp_detection_frames.append(frame_idx)

                frame_detections.append({
                    "frame": frame_idx,
                    "detections": frame_dets,
                })

            frame_idx += 1

        cap.release()

        # Pick sample frames: first, middle, last detection frames + a no-detection frame
        if temp_detection_frames:
            sample_indices = list(set([
                temp_detection_frames[0],
                temp_detection_frames[len(temp_detection_frames) // 2],
                temp_detection_frames[-1],
            ]))
        else:
            sample_indices = [0] if total_frames > 0 else []

        # Re-read video to save sample images with annotations
        cap = cv2.VideoCapture(video_path)
        frame_idx = 0
        det_lookup = {fd["frame"]: fd["detections"] for fd in frame_detections}

        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame_idx in sample_indices:
                annotated = frame.copy()
                if frame_idx in det_lookup:
                    # Colours per object type (BGR)
                    TYPE_COLORS = {
                        "player": (0, 255, 0),    # green
                        "ball":   (0, 255, 255),   # cyan
                    }
                    DEFAULT_COLOR = (0, 165, 255)  # orange fallback
                    DOT_RADIUS = 6

                    for det in det_lookup[frame_idx]:
                        b = det["bbox"]
                        cls_lower = det["class_name"].lower()
                        color = TYPE_COLORS.get(cls_lower, DEFAULT_COLOR)

                        # Bounding box
                        cv2.rectangle(annotated,
                                      (int(b["x1"]), int(b["y1"])),
                                      (int(b["x2"]), int(b["y2"])),
                                      color, 2)

                        # Center dot — always-visible type indicator
                        cx = int((b["x1"] + b["x2"]) / 2)
                        cy = int((b["y1"] + b["y2"]) / 2)
                        cv2.circle(annotated, (cx, cy), DOT_RADIUS, color, -1)
                        cv2.circle(annotated, (cx, cy), DOT_RADIUS, (255, 255, 255), 1)

                        # Label with type prefix + background
                        label = f"{det['class_name'].upper()} {det['confidence']:.2f}"
                        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
                        lx, ly = int(b["x1"]), int(b["y1"]) - 8
                        cv2.rectangle(annotated, (lx, ly - th - 4), (lx + tw + 4, ly + 2), (0, 0, 0), -1)
                        cv2.putText(annotated, label,
                                    (lx + 2, ly),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                sample_path = os.path.join(vid_sample_dir, f"frame_{frame_idx}.jpg")
                cv2.imwrite(sample_path, annotated)
            frame_idx += 1
        cap.release()

        # Per-class stats
        class_counts = {}
        for fd in frame_detections:
            for d in fd["detections"]:
                cn = d["class_name"]
                class_counts[cn] = class_counts.get(cn, 0) + 1

        video_result = {
            "filename": filename,
            "total_frames": total_frames,
            "fps": round(fps, 2),
            "resolution": f"{fw}x{fh}",
            "frames_sampled": frames_sampled,
            "frames_with_detections": frames_with_detections,
            "detection_rate": round(frames_with_detections / max(frames_sampled, 1) * 100, 1),
            "total_detections": sum(len(fd["detections"]) for fd in frame_detections),
            "class_counts": class_counts,
            "confidence_stats": {
                "min": round(min(all_confidences), 4) if all_confidences else None,
                "max": round(max(all_confidences), 4) if all_confidences else None,
                "mean": round(np.mean(all_confidences), 4) if all_confidences else None,
                "median": round(float(np.median(all_confidences)), 4) if all_confidences else None,
            },
            "sample_images": [
                f"samples/{filename.replace('.mp4', '')}/frame_{fi}.jpg"
                for fi in sample_indices
            ],
            "frame_detections": frame_detections,
        }

        all_results["videos"].append(video_result)
        print(f"  {total_frames} frames, {frames_with_detections}/{frames_sampled} detected ({video_result['detection_rate']}%)")
        print(f"  Classes: {class_counts}")
        if all_confidences:
            print(f"  Confidence: min={min(all_confidences):.3f} max={max(all_confidences):.3f} mean={np.mean(all_confidences):.3f}")
        print()

    # Save results
    results_path = os.path.join(output_dir, "results.json")
    with open(results_path, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"Results saved to {results_path}")

    # Print summary
    total_sampled = sum(v["frames_sampled"] for v in all_results["videos"])
    total_detected = sum(v["frames_with_detections"] for v in all_results["videos"])
    print(f"\n=== Summary ===")
    print(f"Videos: {len(video_files)}")
    print(f"Overall detection rate: {round(total_detected / max(total_sampled, 1) * 100, 1)}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODEL_PATH)
    parser.add_argument("--videos", default=VIDEOS_DIR)
    parser.add_argument("--output", default=OUTPUT_DIR)
    parser.add_argument("--every", type=int, default=1, help="Inference every N frames")
    parser.add_argument("--conf", type=float, default=0.25, help="Min confidence threshold for display")
    args = parser.parse_args()

    run_test(args.model, args.videos, args.output, args.every, args.conf)
