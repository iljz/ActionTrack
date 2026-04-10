import cv2
import numpy as np
from ultralytics import YOLO

def auto_reframe(input_path, output_path, target_ratio=9/16, smoothing_alpha=0.1):
    # 1. Initialize the "Eyes" (YOLO)
    # Using the nano model for real-time performance. It will auto-download on first run.
    model = YOLO('yolov8n.pt') 

    # 2. Open Video Stream
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise IOError(f"Cannot open video {input_path}")

    # Get original video properties
    orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)

    # Calculate new dimensions for 9:16 crop (maintaining original height)
    crop_h = orig_h
    crop_w = int(crop_h * target_ratio)

    # 3. Setup Video Writer (OpenCV's built-in writer for prototyping)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (crop_w, crop_h))

    # EMA State Variable for the camera center
    smoothed_cx = None

    print(f"Processing: {orig_w}x{orig_h} -> {crop_w}x{crop_h}")

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        # 4. Inference: Run tracking (filtering for class 0: person)
        results = model.track(frame, classes=[0], persist=True, verbose=False)

        target_cx = None

        # 5. Extract bounding box (find the largest person to track)
        if results[0].boxes.id is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy()
            
            # Select the largest bounding box as our primary subject
            areas = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
            target_idx = np.argmax(areas)
            
            x1, y1, x2, y2 = boxes[target_idx]
            target_cx = (x1 + x2) / 2

        # 6. Apply EMA Smoothing Controller
        if target_cx is not None:
            if smoothed_cx is None:
                smoothed_cx = target_cx # Initialize on first detection
            else:
                # EMA Formula: C_t = alpha * Target + (1 - alpha) * C_{t-1}
                smoothed_cx = (smoothing_alpha * target_cx) + ((1 - smoothing_alpha) * smoothed_cx)
        else:
            # Fallback if no target: keep camera still or default to center
            if smoothed_cx is None:
                smoothed_cx = orig_w / 2

        # 7. Calculate Crop Boundaries
        half_w = crop_w / 2
        crop_x1 = int(smoothed_cx - half_w)
        crop_x2 = int(smoothed_cx + half_w)

        # 8. Boundary Clamping (Prevent crashing at the edges of the frame)
        if crop_x1 < 0:
            crop_x2 -= crop_x1
            crop_x1 = 0
        elif crop_x2 > orig_w:
            crop_x1 -= (crop_x2 - orig_w)
            crop_x2 = orig_w

        # Slice the numpy array to crop
        cropped_frame = frame[0:crop_h, crop_x1:crop_x2]

        # 9. Encode and write
        out.write(cropped_frame)

    # Clean up
    cap.release()
    out.release()
    cv2.destroyAllWindows()
    print("Processing complete!")

if __name__ == "__main__":
    # Example usage
    # Ensure you have a video named 'input.mp4' in your directory
    auto_reframe(
        input_path="football_20251129_Pass_59yd_Int_gam958f3b0b7b_Chico_High_School_vs_Foothill_High_School_-_Palo_Cedro.mp4", 
        output_path="output_9x16.mp4", 
        smoothing_alpha=0.08 # Lower is smoother but lags behind fast movement
    )