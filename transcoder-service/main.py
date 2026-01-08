import os, subprocess
from flask import Flask, request, jsonify
from google.cloud import storage, firestore

app = Flask(__name__)
storage_client = storage.Client()
db = firestore.Client()

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    return p.stdout

@app.post("/transcode")
def transcode():
    data = request.get_json(force=True)
    bucket_name = data["bucket"]
    input_path = data["input_path"]
    video_id = data["video_id"]
    uid = data["uid"]

    job_ref = db.collection("jobs").document(video_id)
    job_ref.set({"status": "processing"}, merge=True)

    bucket = storage_client.bucket(bucket_name)
    local_in = f"/tmp/{video_id}.mov"
    bucket.blob(input_path).download_to_filename(local_in)

    local_mp4 = f"/tmp/{video_id}.mp4"
    cmd = [
        "ffmpeg", "-y", "-i", local_in,
        "-vf", "scale='min(1080,iw)':-2,format=yuv420p",
        "-c:v", "libx264", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        local_mp4
    ]
    run(cmd)

    out_path = f"processed/{uid}/{video_id}/video.mp4"
    bucket.blob(out_path).upload_from_filename(local_mp4, content_type="video/mp4")

    job_ref.set({
        "status": "done",
        "outputVideoPath": out_path
    }, merge=True)

    return jsonify({"ok": True})
