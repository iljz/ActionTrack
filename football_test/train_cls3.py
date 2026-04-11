import torch
from ultralytics import YOLO
 
# ── Model Selection ───────────────────────────────────────────────────────────
# yolo26n.pt  = Nano  (~3M params)  – fast, less accurate
# yolo26s.pt  = Small (~11M params) – good balance         ← recommended
# yolo26m.pt  = Medium (~25M params) – best accuracy, slower
model = YOLO("yolo26s.pt")
 
# ── Training ──────────────────────────────────────────────────────────────────
results = model.train(
 
    # ─── Data ───
    data="/home/hice1/ilo8/scratch/adjusted_merged_dataset/data.yaml",
    epochs=120,               # ~6.5k total images — 120 epochs is solid
    imgsz=1280,               # Critical for football detection — ball is tiny
    batch=8,                  # Adjust to GPU VRAM (1280 is memory hungry)
    classes=[0, 1],           # 0=player, 1=ball
    cache=False,              # Avoid OOM on large images
    workers=4,
 
    # ─── Device ───
    device=0 if torch.cuda.is_available() else "cpu",
 
    # ─── Optimizer ───
    optimizer="MuSGD",
    lr0=0.01,                 # Standard starting LR
    lrf=0.01,                 # Cosine decay to lr0 * 0.01
    cos_lr=True,
    warmup_epochs=3.0,        # Slightly longer warmup — two very different datasets merging
    weight_decay=0.0005,
 
    # ─── Loss Weights ───
    # Ball class is heavily outnumbered by player annotations per image
    # (each player image has ~10-22 player boxes, ball images have 1-2 ball boxes)
    box=10.0,                 # Tight bboxes matter — ball is small, player overlap is common
    cls=5.0,                  # Bumped higher than basketball script — worse class imbalance
                              # (player images have many boxes each, ball images have few)
    dfl=1.5,                  # Default distribution focal loss
 
    # ─── Augmentation ───
    mosaic=1.0,               # Mosaic is great — mixes player and ball images together,
                              # giving the model both classes in single training tiles
    mixup=0.15,               # Mild mixup for generalization
    copy_paste=0.4,           # Higher than basketball — paste extra ball instances onto
                              # player images to teach co-occurrence
    degrees=5.0,              # Slight rotation — camera angles vary in broadcast footage
    translate=0.15,           # Slightly more translation — ball can appear anywhere in frame
    scale=0.5,                # Random scale — ball size varies a lot with camera zoom
    fliplr=0.5,               # Horizontal flip — plays go both ways
    erasing=0.3,              # Higher random erasing — ball is often partially occluded
                              # so model needs occlusion robustness
    hsv_h=0.015,              # Standard hue
    hsv_s=0.7,                # Saturation — handles different stadium lighting/turf colors
    hsv_v=0.4,                # Brightness — day games vs night games vs dome
    close_mosaic=15,          # Disable mosaic last 15 epochs for fine-tuning
 
    # ─── Regularization & Early Stopping ───
    patience=25,              # Stop if no mAP improvement for 25 epochs
                              # Tighter than basketball — smaller dataset converges faster
 
    # ─── Checkpoints ───
    save_period=10,           # Save every 10 epochs
)