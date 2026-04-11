# import sys
# import traceback

# print("Step 1: Importing roboflow...", flush=True)
# try:
#     from roboflow import Roboflow
#     print("  OK", flush=True)
# except Exception as e:
#     print(f"  FAILED: {e}")
#     sys.exit(1)

# print("Step 2: Authenticating...", flush=True)
# try:
#     rf = Roboflow(api_key="m0rJ2u8Ti7lxPF7byQgE")
#     print("  OK", flush=True)
# except Exception as e:
#     print(f"  FAILED: {e}")
#     traceback.print_exc()
#     sys.exit(1)

# print("Step 3: Loading workspace...", flush=True)
# try:
#     ws = rf.workspace("isaacs-workspace-inuny")
#     print("  OK", flush=True)
# except Exception as e:
#     print(f"  FAILED: {e}")
#     traceback.print_exc()
#     sys.exit(1)

# print("Step 4: Loading project...", flush=True)
# try:
#     project = ws.project("basketball-player-detection-3-ycjdo-fzwmt")
#     print("  OK", flush=True)
# except Exception as e:
#     print(f"  FAILED: {e}")
#     traceback.print_exc()
#     sys.exit(1)

# print("Step 5: Loading version...", flush=True)
# try:
#     version = project.version(1)
#     print("  OK", flush=True)
# except Exception as e:
#     print(f"  FAILED: {e}")
#     traceback.print_exc()
#     sys.exit(1)

# print("Step 6: Downloading dataset to ../../scratch/ ...", flush=True)
# try:
#     dataset = version.download("yolov8", location="../../scratch/basketball_dataset/")
#     print(f"  OK — saved to: {dataset.location}", flush=True)
# except Exception as e:
#     print(f"  FAILED: {e}")
#     traceback.print_exc()
#     sys.exit(1)

# print("Done!", flush=True)


from roboflow import Roboflow
rf = Roboflow(api_key="m0rJ2u8Ti7lxPF7byQgE")
project = rf.workspace("asas-annotations").project("ai-sports-analytics-system")
version = project.version(7)
dataset = version.download("yolo26", location="../../scratch/basketball_dataset2/")
                