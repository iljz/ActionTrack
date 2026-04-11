import os
import glob
import cv2
import numpy as np
from collections import Counter

# ── Config ────────────────────────────────────────────────────────────────────
VIDEO_DIR = "/workspace/videos"
NUM_FRAMES_TO_SAMPLE = 5
# ─────────────────────────────────────────────────────────────────────────────

def classify_frame_by_color(frame):
    # Convert BGR to HSV color space
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    # Define color ranges
    # Green turf (Football)
    lower_green = np.array([35, 40, 40])
    upper_green = np.array([85, 255, 255])
    
    # Brown/Orange wood (Basketball)
    lower_wood = np.array([10, 50, 50])
    upper_wood = np.array([25, 255, 255])
    
    # Create masks to isolate those colors
    green_mask = cv2.inRange(hsv, lower_green, upper_green)
    wood_mask = cv2.inRange(hsv, lower_wood, upper_wood)
    
    # Count the number of pixels that fall into each category
    green_pixels = cv2.countNonZero(green_mask)
    wood_pixels = cv2.countNonZero(wood_mask)
    
    if green_pixels > wood_pixels:
        return 'FOOTBALL'
    elif wood_pixels > green_pixels:
        return 'BASKETBALL'
    else:
        return 'UNKNOWN'

def main():
    video_files = glob.glob(os.path.join(VIDEO_DIR, "*.mp4"))
    if not video_files:
        print(f"No .mp4 videos found in {VIDEO_DIR}!")
        return

    for video_path in video_files:
        filename = os.path.basename(video_path)
        print(f"=== Processing Video: {filename} ===")
        
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if total_frames == 0:
            print(f"Could not read frames from {filename}\n")
            continue

        step = total_frames // (NUM_FRAMES_TO_SAMPLE + 1)
        frame_indices = [step * i for i in range(1, NUM_FRAMES_TO_SAMPLE + 1)]
        predictions = []

        for frame_idx in frame_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret:
                continue

            predicted_class = classify_frame_by_color(frame)
            predictions.append(predicted_class)
            print(f"  -> Frame {frame_idx:04d}: {predicted_class}")

        cap.release()

        if predictions:
            vote_counts = Counter(predictions)
            final_decision = vote_counts.most_common(1)[0][0]
            print(f">>> FINAL DECISION FOR {filename}: {final_decision} <<<\n")

if __name__ == "__main__":
    main()