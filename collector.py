import json
import time
from flask import Flask, request, jsonify, send_from_directory
from flask_socketio import SocketIO

app = Flask(__name__, static_folder="static")
socketio = SocketIO(app, cors_allowed_origins="*")

events = []   # in-memory log of every infection event

@app.route("/event", methods=["POST"])
def receive_event():
    """Device agents POST infection events here."""
    data = request.get_json()
    data["received"] = time.time()
    events.append(data)
    print(f"[collector] {data}", flush=True)
    socketio.emit("infection", data)   # push live to browser
    return jsonify({"ok": True})

@app.route("/events")
def get_events():
    """Dashboard polls this on load to catch up on missed events."""
    return jsonify(events)

@app.route("/")
def dashboard():
    return send_from_directory(".", "dashboard.html")

if __name__ == "__main__":
    import eventlet
    import eventlet.wsgi
    print("[collector] starting on port 5000", flush=True)
    socketio.run(app, host="0.0.0.0", port=5000)
