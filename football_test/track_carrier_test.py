"""
Football player tracking + ball carrier identification test.

Pipeline:
  1. YOLO detection (players + ball) via model.track() with BotSORT
  2. BotSORT maintains persistent player track IDs
  3. Ball carrier = nearest player to ball when ball is detected (anchor events)
  4. Carrier persists forward through track ID when ball is not visible

Usage:
    python football_test/track_carrier_test.py
    python football_test/track_carrier_test.py --every 1 --conf 0.3
"""

import os
import json
import cv2
import math
import argparse
import numpy as np
from datetime import datetime
from collections import defaultdict
from ultralytics import YOLO

VIDEOS_DIR = "football_test/videos"
OUTPUT_DIR = "football_test/carrier_results"
MODEL_PATH = "football_test/best.pt"

# Carrier assignment
MAX_BALL_PLAYER_DIST = 150  # max pixel distance to assign ball to a player
CARRIER_PERSIST_FRAMES = 90  # how many frames to persist carrier without new anchor
DIRECTION_CHANGE_THRESH = 60  # px/frame velocity change to break carrier persistence


def bbox_center(bbox):
    """Get center of a bbox dict {x1,y1,x2,y2}."""
    return ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)


def bbox_bottom_center(bbox):
    """Bottom-center — better proxy for player feet / ball on ground."""
    return ((bbox[0] + bbox[2]) / 2, bbox[3])


def dist(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def process_video(model, video_path, every_n=1, min_conf=0.25):
    """
    Run full pipeline on one video.
    Returns per-frame tracking data and carrier assignments.
    """
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    # Use model.track with BotSORT for persistent IDs
    # We need to process frame-by-frame with persist=True
    cap = cv2.VideoCapture(video_path)

    frame_data = []          # per-frame results
    track_history = defaultdict(list)  # track_id -> list of (frame, cx, cy)
    carrier_id = None        # current ball carrier track ID
    carrier_frame = -999     # frame when carrier was last anchored
    anchor_events = []       # frames where ball->player assignment happened
    ball_detections = []     # all ball detection events

    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        players = []
        balls = []

        if frame_idx % every_n == 0:
            # Run tracking with BotSORT (persist=True keeps IDs across frames)
            results = model.track(
                frame,
                persist=True,
                tracker="botsort.yaml",
                conf=min_conf,
                verbose=False,
            )
            result = results[0]
            boxes = result.boxes

            if boxes is not None and len(boxes) > 0:
                for i in range(len(boxes)):
                    cls_id = int(boxes.cls[i])
                    cls_name = model.names[cls_id]
                    conf = float(boxes.conf[i])
                    x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy().tolist()

                    # Track ID (may be None if tracker hasn't assigned yet)
                    track_id = None
                    if boxes.id is not None:
                        track_id = int(boxes.id[i])

                    det = {
                        "class": cls_name,
                        "class_id": cls_id,
                        "conf": round(conf, 4),
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                        "track_id": track_id,
                    }

                    if cls_name.lower() == "player":
                        players.append(det)
                        if track_id is not None:
                            cx, cy = bbox_center(det["bbox"])
                            track_history[track_id].append((frame_idx, cx, cy))
                    elif cls_name.lower() == "ball":
                        balls.append(det)

            # --- Ball carrier logic ---
            if balls and players:
                # Find highest confidence ball
                best_ball = max(balls, key=lambda b: b["conf"])
                ball_center = bbox_center(best_ball["bbox"])

                ball_detections.append({
                    "frame": frame_idx,
                    "ball_center": [round(ball_center[0], 1), round(ball_center[1], 1)],
                    "conf": best_ball["conf"],
                })

                # Find nearest player with a track ID
                nearest_player = None
                nearest_dist = float("inf")
                for p in players:
                    if p["track_id"] is None:
                        continue
                    p_center = bbox_bottom_center(p["bbox"])
                    d = dist(ball_center, p_center)
                    if d < nearest_dist:
                        nearest_dist = d
                        nearest_player = p

                if nearest_player and nearest_dist <= MAX_BALL_PLAYER_DIST:
                    carrier_id = nearest_player["track_id"]
                    carrier_frame = frame_idx
                    anchor_events.append({
                        "frame": frame_idx,
                        "carrier_track_id": carrier_id,
                        "distance": round(nearest_dist, 1),
                        "ball_conf": best_ball["conf"],
                    })

            # Check if carrier persistence should expire
            if carrier_id is not None:
                frames_since_anchor = frame_idx - carrier_frame
                if frames_since_anchor > CARRIER_PERSIST_FRAMES:
                    carrier_id = None

                # Check for sudden direction change in carrier track
                elif carrier_id in track_history and len(track_history[carrier_id]) >= 3:
                    hist = track_history[carrier_id]
                    if len(hist) >= 3:
                        # Compare last two velocity vectors
                        _, x1h, y1h = hist[-3]
                        _, x2h, y2h = hist[-2]
                        _, x3h, y3h = hist[-1]
                        v1 = (x2h - x1h, y2h - y1h)
                        v2 = (x3h - x2h, y3h - y2h)
                        vel_change = math.hypot(v2[0] - v1[0], v2[1] - v1[1])
                        if vel_change > DIRECTION_CHANGE_THRESH:
                            # Big direction change — might be a tackle/handoff
                            # Don't clear carrier yet, but mark it
                            pass

        # Record frame data
        frame_entry = {
            "frame": frame_idx,
            "players": players,
            "balls": balls,
            "carrier_track_id": carrier_id,
        }
        frame_data.append(frame_entry)

        frame_idx += 1
        if frame_idx % 100 == 0:
            print(f"    frame {frame_idx}/{total_frames}", end="\r")

    cap.release()
    print(f"    frame {frame_idx}/{total_frames}")

    return {
        "total_frames": total_frames,
        "fps": round(fps, 2),
        "resolution": f"{fw}x{fh}",
        "frame_data": frame_data,
        "anchor_events": anchor_events,
        "ball_detections": ball_detections,
        "unique_tracks": len(track_history),
        "track_summary": {
            str(tid): len(positions) for tid, positions in track_history.items()
        },
    }


def annotate_frame(frame, frame_data):
    """Helper to annotate a single frame with tracking + carrier info.

    Visual legend:
      - Players: GREEN box + green dot at center.  Label: "PLAYER #id conf"
      - Ball carrier: RED box + red dot at center.  Label: "CARRIER #id conf"
      - Ball: CYAN circle + cyan dot at center.     Label: "BALL conf"
    A colored dot is always drawn at the center of every tracked object so the
    object type is identifiable even when bounding boxes overlap.
    """
    annotated = frame.copy()
    fd = frame_data

    # Colours (BGR)
    COLOR_PLAYER  = (0, 255, 0)    # green
    COLOR_CARRIER = (0, 0, 255)    # red
    COLOR_BALL    = (0, 255, 255)  # cyan

    DOT_RADIUS = 6

    # --- Draw players ---
    for p in fd["players"]:
        b = p["bbox"]
        is_carrier = (p["track_id"] is not None and
                      p["track_id"] == fd["carrier_track_id"])
        color = COLOR_CARRIER if is_carrier else COLOR_PLAYER
        thickness = 3 if is_carrier else 1

        # Bounding box
        cv2.rectangle(annotated,
                      (int(b[0]), int(b[1])),
                      (int(b[2]), int(b[3])),
                      color, thickness)

        # Center dot — always visible indicator of object type
        cx = int((b[0] + b[2]) / 2)
        cy = int((b[1] + b[3]) / 2)
        cv2.circle(annotated, (cx, cy), DOT_RADIUS, color, -1)
        cv2.circle(annotated, (cx, cy), DOT_RADIUS, (255, 255, 255), 1)  # white outline

        # Label with object type prefix
        label_parts = ["CARRIER" if is_carrier else "PLAYER"]
        if p["track_id"] is not None:
            label_parts.append(f"#{p['track_id']}")
        label_parts.append(f"{p['conf']:.2f}")
        label = " ".join(label_parts)

        # Label background for readability
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        lx, ly = int(b[0]), int(b[1]) - 6
        cv2.rectangle(annotated, (lx, ly - th - 4), (lx + tw + 4, ly + 2), (0, 0, 0), -1)
        cv2.putText(annotated, label, (lx + 2, ly),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

    # --- Draw balls ---
    for ball in fd["balls"]:
        b = ball["bbox"]
        cx = int((b[0] + b[2]) / 2)
        cy = int((b[1] + b[3]) / 2)
        rx = int((b[2] - b[0]) / 2)
        ry = int((b[3] - b[1]) / 2)

        # Ellipse around ball (more natural than rectangle for a ball)
        cv2.ellipse(annotated, (cx, cy), (rx, ry), 0, 0, 360, COLOR_BALL, 2)

        # Center dot
        cv2.circle(annotated, (cx, cy), DOT_RADIUS, COLOR_BALL, -1)
        cv2.circle(annotated, (cx, cy), DOT_RADIUS, (255, 255, 255), 1)

        # Label
        label = f"BALL {ball['conf']:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        lx, ly = int(b[0]), int(b[1]) - 6
        cv2.rectangle(annotated, (lx, ly - th - 4), (lx + tw + 4, ly + 2), (0, 0, 0), -1)
        cv2.putText(annotated, label, (lx + 2, ly),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_BALL, 1)

    # --- Frame info + legend bar ---
    info = f"Frame {fd['frame']}"
    if fd["carrier_track_id"] is not None:
        info += f" | Carrier: #{fd['carrier_track_id']}"
    cv2.putText(annotated, info, (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    # Compact legend in top-right corner
    h, w = annotated.shape[:2]
    legend_x = w - 220
    legend_y = 10
    cv2.rectangle(annotated, (legend_x - 5, legend_y - 2),
                  (w - 5, legend_y + 58), (0, 0, 0), -1)
    cv2.circle(annotated, (legend_x + 8, legend_y + 12), 5, COLOR_PLAYER, -1)
    cv2.putText(annotated, "PLAYER", (legend_x + 20, legend_y + 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_PLAYER, 1)
    cv2.circle(annotated, (legend_x + 8, legend_y + 30), 5, COLOR_CARRIER, -1)
    cv2.putText(annotated, "CARRIER", (legend_x + 20, legend_y + 34),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_CARRIER, 1)
    cv2.circle(annotated, (legend_x + 8, legend_y + 48), 5, COLOR_BALL, -1)
    cv2.putText(annotated, "BALL", (legend_x + 20, legend_y + 52),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_BALL, 1)

    return annotated


def save_annotated_video(video_path, video_result, output_dir):
    """Save full annotated video with tracking + carrier highlighting."""
    videos_dir = os.path.join(output_dir, "videos")
    os.makedirs(videos_dir, exist_ok=True)

    basename = os.path.splitext(os.path.basename(video_path))[0]
    output_path = os.path.join(videos_dir, f"{basename}_annotated.mp4")

    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # Setup video writer
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (fw, fh))

    # Build lookup for frame data
    fd_lookup = {fd["frame"]: fd for fd in video_result["frame_data"]}

    frame_idx = 0
    total_frames = video_result["total_frames"]

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        # Annotate frame if we have data for it
        if frame_idx in fd_lookup:
            frame = annotate_frame(frame, fd_lookup[frame_idx])

        out.write(frame)
        frame_idx += 1

        if frame_idx % 100 == 0:
            print(f"    Writing frame {frame_idx}/{total_frames}", end="\r")

    cap.release()
    out.release()
    print(f"    Writing frame {frame_idx}/{total_frames}")

    return f"videos/{basename}_annotated.mp4"


def save_sample_frames(model, video_path, video_result, output_dir):
    """Save annotated sample frames showing tracking + carrier."""
    samples_dir = os.path.join(output_dir, "samples")
    os.makedirs(samples_dir, exist_ok=True)

    basename = os.path.splitext(os.path.basename(video_path))[0]
    vid_dir = os.path.join(samples_dir, basename)
    os.makedirs(vid_dir, exist_ok=True)

    # Pick frames: first anchor, mid anchor, last anchor, + a few evenly spaced
    anchors = video_result["anchor_events"]
    sample_frames = set()

    if anchors:
        sample_frames.add(anchors[0]["frame"])
        sample_frames.add(anchors[len(anchors) // 2]["frame"])
        sample_frames.add(anchors[-1]["frame"])

    total = video_result["total_frames"]
    for i in range(0, total, max(1, total // 5)):
        sample_frames.add(i)
        if len(sample_frames) >= 8:
            break

    # Build lookup for frame data
    fd_lookup = {}
    for fd in video_result["frame_data"]:
        if fd["frame"] in sample_frames:
            fd_lookup[fd["frame"]] = fd

    cap = cv2.VideoCapture(video_path)
    frame_idx = 0
    saved_paths = []

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx in fd_lookup:
            annotated = annotate_frame(frame, fd_lookup[frame_idx])
            path = os.path.join(vid_dir, f"frame_{frame_idx}.jpg")
            cv2.imwrite(path, annotated)
            saved_paths.append(f"samples/{basename}/frame_{frame_idx}.jpg")

        frame_idx += 1

    cap.release()
    return saved_paths


def main():
    parser = argparse.ArgumentParser(description="Football tracking + carrier test")
    parser.add_argument("--model", default=MODEL_PATH)
    parser.add_argument("--videos", default=VIDEOS_DIR)
    parser.add_argument("--video", default=None, help="Single video filename (in --videos dir)")
    parser.add_argument("--output", default=OUTPUT_DIR)
    parser.add_argument("--every", type=int, default=1, help="Inference every N frames")
    parser.add_argument("--conf", type=float, default=0.25, help="Min confidence")
    parser.add_argument("--max-dist", type=float, default=MAX_BALL_PLAYER_DIST,
                        help="Max ball-to-player distance for carrier assignment")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)

    model = YOLO(args.model)
    print(f"Model classes: {model.names}")

    video_files = sorted([
        f for f in os.listdir(args.videos)
        if f.lower().endswith((".mp4", ".mov", ".avi"))
    ])

    if args.video:
        video_files = [f for f in video_files if args.video in f]
        if not video_files:
            print(f"No video matching '{args.video}' found in {args.videos}")
            return

    print(f"Found {len(video_files)} videos\n")

    all_results = {
        "run_timestamp": datetime.now().isoformat(),
        "model_path": args.model,
        "class_names": {str(k): v for k, v in model.names.items()},
        "config": {
            "inference_every_n": args.every,
            "min_confidence": args.conf,
            "max_ball_player_dist": args.max_dist,
            "carrier_persist_frames": CARRIER_PERSIST_FRAMES,
        },
        "videos": [],
    }

    for vid_idx, filename in enumerate(video_files):
        video_path = os.path.join(args.videos, filename)
        print(f"[{vid_idx+1}/{len(video_files)}] {filename}")

        video_result = process_video(model, video_path, args.every, args.conf)

        # Save annotated video
        print(f"  Saving annotated video...")
        video_path_rel = save_annotated_video(video_path, video_result, args.output)

        # Save sample frames
        print(f"  Saving sample frames...")
        sample_paths = save_sample_frames(model, video_path, video_result, args.output)

        # Compute summary stats
        total_player_dets = sum(len(fd["players"]) for fd in video_result["frame_data"])
        total_ball_dets = sum(len(fd["balls"]) for fd in video_result["frame_data"])
        frames_with_carrier = sum(
            1 for fd in video_result["frame_data"] if fd["carrier_track_id"] is not None
        )
        unique_carriers = set(
            fd["carrier_track_id"] for fd in video_result["frame_data"]
            if fd["carrier_track_id"] is not None
        )

        # Slim down frame_data for JSON (drop empty frames to save space)
        slim_frames = []
        for fd in video_result["frame_data"]:
            if fd["players"] or fd["balls"] or fd["carrier_track_id"] is not None:
                slim_frames.append(fd)

        video_entry = {
            "filename": filename,
            "annotated_video": video_path_rel,
            "total_frames": video_result["total_frames"],
            "fps": video_result["fps"],
            "resolution": video_result["resolution"],
            "unique_player_tracks": video_result["unique_tracks"],
            "total_player_detections": total_player_dets,
            "total_ball_detections": total_ball_dets,
            "anchor_events": video_result["anchor_events"],
            "anchor_count": len(video_result["anchor_events"]),
            "ball_detection_frames": len(video_result["ball_detections"]),
            "frames_with_carrier": frames_with_carrier,
            "carrier_coverage": round(frames_with_carrier / max(video_result["total_frames"], 1) * 100, 1),
            "unique_carrier_ids": sorted(unique_carriers),
            "track_summary": video_result["track_summary"],
            "sample_images": sample_paths,
            "frame_data": slim_frames,
        }
        all_results["videos"].append(video_entry)

        print(f"  {video_result['total_frames']} frames | "
              f"{video_result['unique_tracks']} player tracks | "
              f"{total_ball_dets} ball dets | "
              f"{len(video_result['anchor_events'])} anchors | "
              f"carrier coverage: {video_entry['carrier_coverage']}%")
        print(f"  Unique carriers: {sorted(unique_carriers)}")
        print()

    # Save results
    results_path = os.path.join(args.output, "results.json")
    with open(results_path, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"Results saved to {results_path}")

    # Overall summary
    total_anchors = sum(v["anchor_count"] for v in all_results["videos"])
    total_ball = sum(v["total_ball_detections"] for v in all_results["videos"])
    avg_coverage = np.mean([v["carrier_coverage"] for v in all_results["videos"]]) if all_results["videos"] else 0
    print(f"\n=== Summary ===")
    print(f"Videos: {len(video_files)}")
    print(f"Total ball detections: {total_ball}")
    print(f"Total anchor events: {total_anchors}")
    print(f"Avg carrier coverage: {avg_coverage:.1f}%")


if __name__ == "__main__":
    main()
