# import os
# import cv2
# from inference_sdk import InferenceHTTPClient

# VIDEO_PATH = "bball_clip.mp4"
# OUTPUT_FRAMES_DIR = "sample_frames"
# API_KEY = "aSxe7QWWLrascC5kqox2"
# MODEL_ID = "basketball-players-fy4c2/25"

# os.makedirs(OUTPUT_FRAMES_DIR, exist_ok=True)

# cap = cv2.VideoCapture(VIDEO_PATH)
# if not cap.isOpened():
#     raise RuntimeError(f"Could not open video: {VIDEO_PATH}")

# total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
# fps = cap.get(cv2.CAP_PROP_FPS)

# print(f"Total frames: {total_frames}")
# print(f"FPS: {fps}")

# sample_indices = [0, total_frames // 4, total_frames // 2, 3 * total_frames // 4]
# saved_paths = []

# for i, frame_idx in enumerate(sample_indices):
#     cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
#     ok, frame = cap.read()
#     if not ok:
#         print(f"Could not read frame {frame_idx}")
#         continue

#     out_path = os.path.join(OUTPUT_FRAMES_DIR, f"frame_{i}.jpg")
#     cv2.imwrite(out_path, frame)
#     saved_paths.append(out_path)
#     print(f"Saved {out_path}")

# cap.release()

# client = InferenceHTTPClient(
#     api_url="https://serverless.roboflow.com",
#     api_key=API_KEY
# )

# for frame_path in saved_paths:
#     print(f"\nRunning inference on {frame_path}")
#     result = client.infer(frame_path, model_id=MODEL_ID)
#     print(result)

import cv2
from inference_sdk import InferenceHTTPClient

VIDEO_PATH = "bball_clip2.mp4"
API_KEY = "aSxe7QWWLrascC5kqox2"
MODEL_ID = "basketball-players-fy4c2/25"

client = InferenceHTTPClient(
    api_url="https://serverless.roboflow.com",
    api_key=API_KEY
)

cap = cv2.VideoCapture(VIDEO_PATH)
frame_idx = 0

while True:
    ok, frame = cap.read()
    if not ok:
        break

    # optional: skip frames to make it faster
    # if frame_idx % 5 != 0:
    #     frame_idx += 1
    #     continue

    temp_path = "temp_frame.jpg"
    cv2.imwrite(temp_path, frame)

    result = client.infer(temp_path, model_id=MODEL_ID)

    ball_preds = [p for p in result["predictions"] if p["class"] == "Ball"]

    if ball_preds:
        best_ball = max(ball_preds, key=lambda p: p["confidence"])
        print(
            f"frame {frame_idx}: "
            f"ball center=({best_ball['x']:.1f}, {best_ball['y']:.1f}) "
            f"conf={best_ball['confidence']:.3f}"
        )
    else:
        print(f"frame {frame_idx}: no ball")

    frame_idx += 1

cap.release()