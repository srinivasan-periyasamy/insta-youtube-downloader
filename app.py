cat > ~/insta-youtube-downloader/app.py << 'PYEOF'
from flask import Flask, request, send_file, render_template, jsonify
import yt_dlp
import os
import uuid
import threading
import time

app = Flask(__name__)

DOWNLOAD_FOLDER = "downloads"
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)


def delete_file_later(filepath, delay=300):
    def delete():
        time.sleep(delay)
        if os.path.exists(filepath):
            os.remove(filepath)
    thread = threading.Thread(target=delete)
    thread.daemon = True
    thread.start()


def get_ydl_opts(extra={}):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "http_headers": {
            "User-Agent": "com.google.android.youtube/19.09.37 (Linux; U; Android 11) gzip",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
        },
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "ios"],
                "player_skip": ["webpage", "configs"],
            }
        },
        "socket_timeout": 60,
        "retries": 15,
        "fragment_retries": 15,
        "file_access_retries": 10,
        "buffersize": 1024,
        "http_chunk_size": 10485760,
    }
    if os.path.exists("cookies.txt"):
        opts["cookiefile"] = "cookies.txt"
    opts.update(extra)
    return opts


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/info", methods=["POST"])
def get_info():
    data = request.json
    url = data.get("url")

    if not url:
        return jsonify({"error": "No URL provided"}), 400

    opts = get_ydl_opts({"skip_download": True})

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return jsonify({
                "success": True,
                "title": info.get("title", "Unknown"),
                "thumbnail": info.get("thumbnail", ""),
                "duration": info.get("duration", 0),
                "uploader": info.get("uploader", "Unknown"),
                "platform": info.get("extractor_key", "Unknown")
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/download", methods=["POST"])
def download():
    data = request.json
    url = data.get("url")
    quality = data.get("quality", "best")

    if not url:
        return jsonify({"error": "No URL provided"}), 400

    file_id = str(uuid.uuid4())
    output_template = os.path.join(DOWNLOAD_FOLDER, f"{file_id}.%(ext)s")

    if quality == "audio":
        format_selector = "bestaudio/best"
        postprocessors = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
        merge_format = None
    elif quality == "720":
        format_selector = "bestvideo[height<=720]+bestaudio/best"
        postprocessors = []
        merge_format = "mp4"
    elif quality == "480":
        format_selector = "bestvideo[height<=480]+bestaudio/best"
        postprocessors = []
        merge_format = "mp4"
    elif quality == "1080":
        format_selector = "bestvideo[height<=1080]+bestaudio/best"
        postprocessors = []
        merge_format = "mp4"
    else:
        format_selector = "bestvideo+bestaudio/best"
        postprocessors = []
        merge_format = "mp4"

    extra = {
        "format": format_selector,
        "outtmpl": output_template,
    }

    if merge_format:
        extra["merge_output_format"] = merge_format
    if postprocessors:
        extra["postprocessors"] = postprocessors

    opts = get_ydl_opts(extra)

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get("title", "video")

        downloaded_file = None
        for f in os.listdir(DOWNLOAD_FOLDER):
            if f.startswith(file_id):
                downloaded_file = f
                break

        if not downloaded_file:
            return jsonify({"error": "File not found after download"}), 500

        delete_file_later(os.path.join(DOWNLOAD_FOLDER, downloaded_file))

        return jsonify({
            "success": True,
            "file_id": file_id,
            "filename": downloaded_file,
            "title": title
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/get/<file_id>")
def get_file(file_id):
    for f in os.listdir(DOWNLOAD_FOLDER):
        if f.startswith(file_id):
            filepath = os.path.join(DOWNLOAD_FOLDER, f)
            return send_file(
                filepath,
                as_attachment=True,
                download_name=f
            )
    return jsonify({"error": "File not found or expired"}), 404


@app.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
PYEOF
