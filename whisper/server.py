"""
Whisper Transcription Server

Lightweight HTTP API wrapping OpenAI Whisper for local speech-to-text.
Receives audio file paths or raw audio data, returns transcription text.
"""

import os
import json
import logging
import tempfile

from flask import Flask, request, jsonify
import whisper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [whisper] %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Model loading (happens once at startup)
# ---------------------------------------------------------------------------

MODEL_NAME = os.environ.get("WHISPER_MODEL", "base")
LANGUAGE = os.environ.get("WHISPER_LANGUAGE", "en")
DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")

log.info("Loading Whisper model '%s' on device '%s'...", MODEL_NAME, DEVICE)
model = whisper.load_model(MODEL_NAME, device=DEVICE)
log.info("Whisper model loaded successfully.")


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "model": MODEL_NAME, "device": DEVICE})


@app.route("/transcribe", methods=["POST"])
def transcribe():
    """
    Transcribe audio.

    Accepts either:
      - JSON body: {"file_path": "/simplex-files/some-audio.ogg"}
      - Multipart form: audio file upload as 'file' field
    """
    audio_path = None
    temp_file = None

    try:
        content_type = request.content_type or ""

        if "application/json" in content_type:
            data = request.get_json(force=True)
            audio_path = data.get("file_path")
            if not audio_path:
                return jsonify({"error": "Missing 'file_path' in request body"}), 400
            if not os.path.isfile(audio_path):
                return jsonify({"error": f"File not found: {audio_path}"}), 404

        elif "multipart/form-data" in content_type:
            if "file" not in request.files:
                return jsonify({"error": "No 'file' in multipart upload"}), 400
            uploaded = request.files["file"]
            temp_file = tempfile.NamedTemporaryFile(
                suffix=os.path.splitext(uploaded.filename or ".ogg")[1],
                delete=False,
            )
            uploaded.save(temp_file.name)
            audio_path = temp_file.name

        else:
            return jsonify({"error": "Unsupported Content-Type"}), 415

        log.info("Transcribing: %s", audio_path)

        lang = LANGUAGE if LANGUAGE != "auto" else None
        result = model.transcribe(audio_path, language=lang)

        text = result.get("text", "").strip()
        detected_lang = result.get("language", LANGUAGE)

        log.info("Transcribed (%s): %s", detected_lang, text[:100])

        return jsonify({
            "text": text,
            "language": detected_lang,
        })

    except Exception as e:
        log.exception("Transcription failed")
        return jsonify({"error": str(e)}), 500

    finally:
        if temp_file and os.path.exists(temp_file.name):
            os.unlink(temp_file.name)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("WHISPER_PORT", "9000"))
    log.info("Whisper server starting on port %d", port)
    app.run(host="0.0.0.0", port=port)
