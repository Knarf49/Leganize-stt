import os
import time
import threading
import subprocess
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI
import requests
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename

# ----------------------------
# Load ENV & Create Client
# ----------------------------
try:
    load_dotenv()
    openAI_key = os.getenv("OPENAI_API_KEY")
    if not openAI_key:
        raise ValueError("OPENAI_API_KEY not found in .env")

    client = OpenAI(api_key=openAI_key)

except Exception as e:
    raise RuntimeError(f"❌ Failed to initialize OpenAI client: {e}")

# ----------------------------
# Flask App Setup
# ----------------------------
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100 MB max upload
app.config['UPLOAD_FOLDER'] = 'uploads'
ALLOWED_EXTENSIONS = {'wav', 'mp3', 'm4a', 'ogg', 'flac', 'webm'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ----------------------------
# Loading Indicator
# ----------------------------
loading = False

def show_loading():
    dots = ""
    while loading:
        dots = "." if dots == "..." else dots + "."
        print(f"\r⏳ Transcribing audio{dots}", end="", flush=True)
        time.sleep(0.5)
#TODO: test transcribe work flow 
# ----------------------------
# Send Chunks to Backend API
# ----------------------------
def send_chunks_to_backend(segments, room_id: str, access_token: str):
    """Send transcription chunks to Leganize backend API"""
    backendUrl = os.getenv("BACKEND_URL")
    api_url = f"{backendUrl}/api/room/{room_id}/chunks"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    # Format chunks for API
    chunks = []
    for seg in segments:
        chunks.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": seg["text"]
        })
    
    payload = {"chunks": chunks}
    
    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        print(f"✅ Chunks sent to backend successfully")
        return {"success": True, "response": response.json()}
    except requests.exceptions.RequestException as e:
        error_msg = f"❌ Failed to send chunks to backend: {e}"
        print(error_msg)
        return {"success": False, "error": str(e)}

# ----------------------------
# Transcription Function
# ----------------------------
def transcribe_audio_to_txt(audio_path: str, return_result=False, room_id=None, access_token=None):
    global loading

    if not os.path.exists(audio_path):
        error_msg = f"❌ Audio file not found: {audio_path}"
        print(error_msg)
        if return_result:
            return {"error": error_msg}
        return

    # Check file size (OpenAI limit: 25 MB)
    file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
    compressed_path = audio_path
    
    if file_size_mb > 25:
        msg = f"⚠️  File size: {file_size_mb:.2f} MB (limit: 25 MB)"
        print(msg)
        print("🔄 Compressing audio file...")
        
        # Compress using ffmpeg
        base_name = os.path.splitext(audio_path)[0]
        compressed_path = f"{base_name}_compressed.mp3"
        
        try:
            subprocess.run([
                "ffmpeg", "-i", audio_path,
                "-ac", "1",  # mono
                "-ar", "16000",  # 16kHz sample rate
                "-b:a", "32k",  # 32kbps bitrate
                "-y",  # overwrite
                compressed_path
            ], check=True, capture_output=True)
            
            compressed_size_mb = os.path.getsize(compressed_path) / (1024 * 1024)
            print(f"✅ Compressed to {compressed_size_mb:.2f} MB")
            
        except subprocess.CalledProcessError as e:
            error_msg = f"❌ Compression failed: {e}"
            print(error_msg)
            if return_result:
                return {"error": error_msg}
            return

    if not return_result:
        loading = True
        loader_thread = threading.Thread(target=show_loading)
        loader_thread.start()

    try:
        # --- Call OpenAI Whisper ---
        with open(compressed_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                file=audio_file,
                model="whisper-1",
                language="th",
                response_format="verbose_json"
            )

        # --- Prepare output path ---
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_dir = "transcripts"
        os.makedirs(output_dir, exist_ok=True)

        output_path = os.path.join(
            output_dir,
            f"meeting_transcript_{ts}.timestamps.txt"
        )

        # --- Write TXT file ---
        with open(output_path, "w", encoding="utf-8") as f:
            for seg in transcript.segments:
                start = f"{seg.start:.2f}"
                end = f"{seg.end:.2f}"
                text = seg.text.strip()

                f.write(f"[{start}s - {end}s] {text}\n")

        print(f"\r✅ Transcription finished")
        print(f"📄 Transcript saved to: {output_path}")
        
        segments_list = [
            {
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip()
            } for seg in transcript.segments
        ]
        
        # Send chunks to backend if room_id and access_token provided
        backend_response = None
        if return_result and room_id and access_token:
            print(f"📤 Sending chunks to backend (Room ID: {room_id})...")
            backend_response = send_chunks_to_backend(segments_list, room_id, access_token)
        
        if return_result:
            result = {
                "success": True,
                "transcript_file": output_path,
                "text": transcript.text,
                "segments": segments_list
            }
            if backend_response:
                result["backend_response"] = backend_response
            return result

    except Exception as e:
        error_msg = f"❌ Error during transcription: {e}"
        print(f"\r{error_msg}")
        if return_result:
            return {"error": str(e)}

    finally:
        # --- Stop loading indicator no matter what ---
        if not return_result:
            loading = False
            loader_thread.join()
        
        # Clean up compressed file
        if compressed_path != audio_path and os.path.exists(compressed_path):
            os.remove(compressed_path)
            if not return_result:
                print("🧹 Cleaned up compressed file")
        
        if not return_result:
            print("🛑 Process ended")

# ----------------------------
# Flask Routes
# ----------------------------
@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "service": "Thai Speech-to-Text API",
        "version": "1.0",
        "endpoints": {
            "/transcribe": "POST - Upload audio file for transcription",
            "/download/<filename>": "GET - Download transcript file"
        }
    })

@app.route('/transcribe', methods=['POST'])
def transcribe():
    # Check if file is in request
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if not allowed_file(file.filename):
        return jsonify({
            "error": f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        }), 400
    
    # Get roomId and accessToken from form data (required)
    room_id = request.form.get('roomId')
    access_token = request.form.get('accessToken')
    
    if not room_id:
        return jsonify({"error": "roomId is required"}), 400
    
    if not access_token:
        return jsonify({"error": "accessToken is required"}), 400
    
    try:
        # Save uploaded file
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Transcribe and send to backend
        result = transcribe_audio_to_txt(
            filepath, 
            return_result=True,
            room_id=room_id,
            access_token=access_token
        )
        
        # Clean up uploaded file
        if os.path.exists(filepath):
            os.remove(filepath)
        
        if "error" in result:
            return jsonify(result), 500
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/download/<filename>', methods=['GET'])
def download(filename):
    filepath = os.path.join("transcripts", filename)
    if os.path.exists(filepath):
        return send_file(filepath, as_attachment=True)
    return jsonify({"error": "File not found"}), 404

# ----------------------------
# Run
# ----------------------------
if __name__ == "__main__":
    import sys
    
    # Check if running as CLI or Flask server
    if len(sys.argv) > 1 and sys.argv[1] == "cli":
        # CLI mode
        audio_file_path = sys.argv[2] if len(sys.argv) > 2 else "test.wav"
        transcribe_audio_to_txt(audio_file_path)
    else:
        # Flask server mode
        port = int(os.getenv('PORT', 5000))
        debug = os.getenv('FLASK_ENV') == 'development'
        print("🚀 Starting Flask server...")
        print(f"📡 Running on port {port}")
        print("📡 API Endpoints:")
        print("   GET  / - API information")
        print("   POST /transcribe - Upload audio file")
        print("   GET  /download/<filename> - Download transcript")
        app.run(host='0.0.0.0', port=port, debug=debug)