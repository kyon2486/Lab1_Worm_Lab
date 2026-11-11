import json
import time
from flask import Flask, request, jsonify, send_from_directory
from flask_socketio import SocketIO

app = Flask(__name__, static_folder="static")
socketio = SocketIO(app, cors_allowed_origins="*")

events = []
config = {"nodes": []}
rules  = []

@app.route("/config", methods=["POST"])
def set_config():
    global config, events, rules
    config = request.get_json()
    events = []
    rules  = []
    socketio.emit("config", config)
    socketio.emit("rules_reset", {})
    return jsonify({"ok": True})

@app.route("/config", methods=["GET"])
def get_config():
    return jsonify(config)

@app.route("/event", methods=["POST"])
def receive_event():
    data = request.get_json()
    data["received"] = time.time()
    events.append(data)
    socketio.emit("infection", data)
    return jsonify({"ok": True})

@app.route("/events")
def get_events():
    return jsonify(events)

@app.route("/rule", methods=["POST"])
def receive_rule():
    data = request.get_json()
    data["received"] = time.time()
    rules.append(data)
    socketio.emit("rule", data)
    return jsonify({"ok": True})

@app.route("/rules")
def get_rules():
    return jsonify(rules)

@app.route("/")
def dashboard():
    return send_from_directory(".", "dashboard.html")

if __name__ == "__main__":
    import eventlet
    import eventlet.wsgi
    print("[+] collector running on port 5000")
    socketio.run(app, host="0.0.0.0", port=5000)
