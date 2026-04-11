"""
Minimal Flask server to serve football test results (detection + carrier tracking).

Usage:
    python football_test/test_server.py
    python football_test/test_server.py --port 5001
"""

import os
import argparse
from flask import Flask, send_file, send_from_directory, jsonify

app = Flask(__name__)
DETECTION_DIR = "football_test/test_results"
CARRIER_DIR = "football_test/carrier_results"


@app.route("/")
def index():
    return send_file("football_test/test_frontend/index.html")


# --- Detection test results ---

@app.route("/api/results")
def get_results():
    path = os.path.join(DETECTION_DIR, "results.json")
    if not os.path.exists(path):
        return jsonify({"error": "No results found. Run run_test.py first."}), 404
    return send_file(path, mimetype="application/json")


@app.route("/api/samples/<path:filepath>")
def get_sample(filepath):
    return send_from_directory(os.path.join(DETECTION_DIR, "samples"), filepath)


# --- Carrier tracking results ---

@app.route("/api/carrier/results")
def get_carrier_results():
    path = os.path.join(CARRIER_DIR, "results.json")
    if not os.path.exists(path):
        return jsonify({"error": "No carrier results found. Run track_carrier_test.py first."}), 404
    return send_file(path, mimetype="application/json")


@app.route("/api/carrier/samples/<path:filepath>")
def get_carrier_sample(filepath):
    return send_from_directory(os.path.join(CARRIER_DIR, "samples"), filepath)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5001)
    parser.add_argument("--host", type=str, default="0.0.0.0")
    args = parser.parse_args()

    print(f"Serving football test results on http://localhost:{args.port}")
    app.run(host=args.host, port=args.port, debug=False)
