"""
Compare two football YOLO models across all videos.
Reports ball detections and anchor events per video for each model.

Usage:
    python football_test/compare_models.py
"""

import os
import json
import cv2
import math
from collections import defaultdict
from ultralytics import YOLO

VIDEOS_DIR = "football_test/videos"
MODEL_A = "football_test/football_model/best_big.pt"
MODEL_B = "football_test/football_model/best_small.pt"
MAX_BALL_PLAYER_DIST = 150
CARRIER_PERSIST_FRAMES = 90


def bbox_center(bbox):
    return ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)


def bbox_bottom_center(bbox):
    return ((bbox[0] + bbox[2]) / 2, bbox[3])


def dist(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def run_model_on_video(model, video_path, min_conf=0.25):
    """Run tracking pipeline, return ball detection count and anchor event count."""
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()

    cap = cv2.VideoCapture(video_path)
    ball_det_count = 0
    anchor_count = 0
    carrier_id = None
    carrier_frame = -999
    frame_idx = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        results = model.track(
            frame, persist=True, tracker="botsort.yaml",
            conf=min_conf, verbose=False,
        )
        result = results[0]
        boxes = result.boxes
        players = []
        balls = []

        if boxes is not None and len(boxes) > 0:
            for i in range(len(boxes)):
                cls_id = int(boxes.cls[i])
                cls_name = model.names[cls_id]
                conf = float(boxes.conf[i])
                x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy().tolist()
                track_id = int(boxes.id[i]) if boxes.id is not None else None

                det = {
                    "class": cls_name, "conf": conf,
                    "bbox": [x1, y1, x2, y2], "track_id": track_id,
                }
                if cls_name.lower() == "player":
                    players.append(det)
                elif cls_name.lower() == "ball":
                    balls.append(det)

        if balls:
            ball_det_count += len(balls)

        if balls and players:
            best_ball = max(balls, key=lambda b: b["conf"])
            ball_center = bbox_center(best_ball["bbox"])
            nearest_dist = float("inf")
            nearest_player = None
            for p in players:
                if p["track_id"] is None:
                    continue
                d = dist(ball_center, bbox_bottom_center(p["bbox"]))
                if d < nearest_dist:
                    nearest_dist = d
                    nearest_player = p
            if nearest_player and nearest_dist <= MAX_BALL_PLAYER_DIST:
                carrier_id = nearest_player["track_id"]
                carrier_frame = frame_idx
                anchor_count += 1

        if carrier_id is not None and (frame_idx - carrier_frame) > CARRIER_PERSIST_FRAMES:
            carrier_id = None

        frame_idx += 1
        if frame_idx % 100 == 0:
            print(f"      frame {frame_idx}/{total_frames}", end="\r")

    cap.release()
    print(f"      frame {frame_idx}/{total_frames}")
    return {"ball_detections": ball_det_count, "anchor_events": anchor_count, "total_frames": total_frames}


def main():
    video_files = sorted([
        f for f in os.listdir(VIDEOS_DIR)
        if f.lower().endswith((".mp4", ".mov", ".avi"))
    ])
    print(f"Found {len(video_files)} videos\n")

    models = {
        "Model_A (best.pt)": YOLO(MODEL_A),
        "Model_B (best_small.pt)": YOLO(MODEL_B),
    }

    for name, m in models.items():
        print(f"{name} classes: {m.names}")
    print()

    results = {name: [] for name in models}

    for name, model in models.items():
        print(f"{'='*60}")
        print(f"  Running: {name}")
        print(f"{'='*60}")
        for vid_idx, filename in enumerate(video_files):
            video_path = os.path.join(VIDEOS_DIR, filename)
            short = filename[:80]
            print(f"  [{vid_idx+1}/{len(video_files)}] {short}")
            stats = run_model_on_video(model, video_path)
            stats["filename"] = filename
            results[name].append(stats)
            print(f"      balls={stats['ball_detections']}  anchors={stats['anchor_events']}")
        print()

    # --- Summary table ---
    print("\n" + "="*120)
    print(f"{'VIDEO':<85} {'BALLS_A':>8} {'BALLS_B':>8} {'ANCH_A':>8} {'ANCH_B':>8} {'WINNER':>10}")
    print("="*120)

    totals = {name: {"balls": 0, "anchors": 0} for name in models}
    model_names = list(models.keys())

    for i, filename in enumerate(video_files):
        short = filename[:82]
        a = results[model_names[0]][i]
        b = results[model_names[1]][i]
        totals[model_names[0]]["balls"] += a["ball_detections"]
        totals[model_names[0]]["anchors"] += a["anchor_events"]
        totals[model_names[1]]["balls"] += b["ball_detections"]
        totals[model_names[1]]["anchors"] += b["anchor_events"]

        if a["ball_detections"] > b["ball_detections"]:
            winner = "A"
        elif b["ball_detections"] > a["ball_detections"]:
            winner = "B"
        else:
            winner = "TIE"

        print(f"{short:<85} {a['ball_detections']:>8} {b['ball_detections']:>8} {a['anchor_events']:>8} {b['anchor_events']:>8} {winner:>10}")

    print("-"*120)
    ta = totals[model_names[0]]
    tb = totals[model_names[1]]
    print(f"{'TOTAL':<85} {ta['balls']:>8} {tb['balls']:>8} {ta['anchors']:>8} {tb['anchors']:>8}")
    print()

    if ta["balls"] > tb["balls"]:
        print(f"Model A detected MORE balls overall ({ta['balls']} vs {tb['balls']})")
    elif tb["balls"] > ta["balls"]:
        print(f"Model B detected MORE balls overall ({tb['balls']} vs {ta['balls']})")
    else:
        print("Both models detected the same number of balls.")

    if ta["anchors"] > tb["anchors"]:
        print(f"Model A had MORE anchor events overall ({ta['anchors']} vs {tb['anchors']})")
    elif tb["anchors"] > ta["anchors"]:
        print(f"Model B had MORE anchor events overall ({tb['anchors']} vs {ta['anchors']})")
    else:
        print("Both models had the same number of anchor events.")

    # Save JSON
    out = {"model_a": model_names[0], "model_b": model_names[1],
           "results_a": results[model_names[0]], "results_b": results[model_names[1]],
           "totals": {"a": ta, "b": tb}}
    out_path = "football_test/compare_results.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nDetailed results saved to {out_path}")


if __name__ == "__main__":
    main()
