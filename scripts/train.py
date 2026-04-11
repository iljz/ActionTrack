import torch
from ultralytics import YOLO

# ── Model Selection ───────────────────────────────────────────────────────────
# yolo26n.pt  = Nano  (~3M params)  – fast, less accurate
# yolo26s.pt  = Small (~11M params) – good balance         ← recommended
# yolo26m.pt  = Medium (~25M params) – best accuracy, slower
model = YOLO("yolo26s.pt")

from roboflow import Roboflow
rf = Roboflow(api_key="-----")
project = rf.workspace("asas-annotations").project("ai-sports-analytics-system")
version = project.version(7)
dataset = version.download("yolo26")
                

# ── Training ──────────────────────────────────────────────────────────────────
results = model.train(
    # ─── Data ───
    # data="/home/hice1/ilo8/scratch/basketball_dataset2/data.yaml",
    # data=dataset,
    data=f"{dataset.location}/data.yaml",
    epochs=150,               # More epochs for 14K images (was 100)
    imgsz=1280,               # Higher res → MUCH better for tiny basketball detection
    batch=8,                  # Smaller batch needed at 1280 resolution (VRAM constraint)
    classes=[0, 1],        # 0=basketball, 1=net, 2=player — drop referee (class 3)
    cache=False,              # Disabled RAM caching (caused the OOM 'Killed' error)

    # ─── Device ───
    device=0 if torch.cuda.is_available() else "cpu",

    # ─── Optimizer ───
    optimizer="MuSGD",        # Keep as requested
    lr0=0.01,                 # Initial learning rate (default 0.01, try 0.001 if unstable)
    lrf=0.01,                 # Final LR = lr0 * lrf (cosine decay target)
    cos_lr=True,              # Cosine LR schedule — smoother decay than linear
    warmup_epochs=3.0,        # LR warmup epochs (default 3)
    weight_decay=0.0005,      # L2 regularization (default 0.0005)

    # ─── Loss Weights (tune for class imbalance) ───
    box=10.0,                 # Box loss weight — BUMPED for tighter bbox on small basketball
    cls=2.0,                  # Classification loss weight — BUMPED hard for basketball/net minority
    dfl=1.5,                  # Distribution focal loss (default 1.5)
    # fl_gamma=2.0,             # Focal loss gamma — enables Focal Loss to force focus on hard/rare objects (ball) and ignore easy ones (players)
    # image_weights=True,       # Oversample images containing the underrepresented classes (basketball/net)

    # ─── Augmentation ───
    mosaic=1.0,               # Mosaic augmentation probability (great for small objects like basketball)
    mixup=0.15,               # MixUp augmentation — helps generalization with 14K images
    copy_paste=0.3,           # Copy-paste augmentation — BUMPED to synthesize more ball/net instances
    degrees=10.0,             # Random rotation ±10°
    translate=0.2,            # Random translation (default 0.1)
    scale=0.9,                # Random scale 0.1-1.9x (default 0.5) — helps detect balls at all sizes
    fliplr=0.5,               # Horizontal flip
    erasing=0.4,              # Random erasing (occlusion robustness)
    hsv_h=0.015,              # Hue augmentation
    hsv_s=0.7,                # Saturation augmentation
    hsv_v=0.4,                # Value/brightness augmentation
    close_mosaic=15,          # Disable mosaic last 15 epochs for fine-tuning (default 10)

    # ─── Regularization & Early Stopping ───
    patience=30,              # Stop if no mAP improvement for 30 epochs (was 100=disabled)

    # ─── Checkpoints ───
    save_period=10,           # Save weights every 10 epochs
)