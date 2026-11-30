import os
import re
import json
import tempfile

from flask import Flask, request, jsonify, send_from_directory
from google import genai

app = Flask(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AQ.Ab8RN6IJjVhv7lh7-oDRFtKjewBbSw5wpQXbFS9XYV4TQ5gUJQ")

client = genai.Client(api_key=GEMINI_API_KEY)

with open("crops.json", "r", encoding="utf-8") as f:
    CROPS = json.load(f)


def detect_language(text, gps_lang):
    if re.search(r'[\u0C00-\u0C7F]', text):
        return "te"

    if re.search(r'[\u0900-\u097F]', text):
        return "hi"

    if re.search(r'[\u0B80-\u0BFF]', text):
        return "ta"

    if re.search(r'[\u0C80-\u0CFF]', text):
        return "kn"

    return gps_lang or "en"


def find_crop(text):
    text = text.lower()

    for crop_name, crop_data in CROPS.items():

        for alias in crop_data["names"]:

            if alias.lower() in text:
                return crop_name, crop_data["price"]

    return None, None


def transcribe_audio(audio_path):
    """
    Uses Gemini to convert speech to text.
    """

    uploaded = client.files.upload(file=audio_path)

    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=[
            uploaded,
            """
            Transcribe this audio.
            Return ONLY the spoken text.
            If silent return exactly SILENT.
            """
        ]
    )

    return response.text.strip()


def ask_gemini(step, language, crop, price, transcript):
    prompt = f"""
You are KisanVaani.

Current State:
{step}

Language:
{language}

Crop:
{crop}

Price:
{price}

Farmer said:
{transcript}

Rules:
- Reply ONLY in {language}
- Keep response under 2 sentences
- Friendly farmer voice

State behavior:
ASK_CROP -> tell price and ask user if happy
CONFIRM_PRICE -> ask yes/no
NEGOTIATE_PRICE -> ask expected price
ASK_QUANTITY -> ask quantity in kg
DONE -> confirm final deal
"""

    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=prompt
    )

    return response.text.strip()


@app.route("/")
def home():
    return send_from_directory(".", "index.html")


@app.route("/api/voice", methods=["POST"])
def process_voice():
    try:

        audio = request.files.get("audio")
        role = request.form.get("role", "farmer")
        gps_lang = request.form.get("gps_lang", "en")
        step = request.form.get("step", "ASK_CROP")

        temp = tempfile.NamedTemporaryFile(delete=False, suffix=".webm")

        audio.save(temp.name)

        transcript = transcribe_audio(temp.name)

        if transcript.upper() == "SILENT":

            return jsonify({
                "status": "success",
                "spoken_response": "Please speak again",
                "transcript": "",
                "crop_found": "",
                "detected_lang": gps_lang,
                "next_state": step
            })

        detected_lang = detect_language(
            transcript,
            gps_lang
        )

        crop, price = find_crop(transcript)

        next_state = step

        if step == "ASK_CROP":
            next_state = "CONFIRM_PRICE"

        elif step == "CONFIRM_PRICE":

            if any(
                x in transcript.lower()
                for x in [
                    "yes",
                    "haan",
                    "అవును",
                    "ಹೌದು"
                ]
            ):
                next_state = "ASK_QUANTITY"

            else:
                next_state = "NEGOTIATE_PRICE"

        elif step == "NEGOTIATE_PRICE":
            next_state = "DONE"

        elif step == "ASK_QUANTITY":
            next_state = "DONE"

        spoken_response = ask_gemini(
            next_state,
            detected_lang,
            crop,
            price,
            transcript
        )

        return jsonify({
            "status": "success",
            "spoken_response": spoken_response,
            "transcript": transcript,
            "crop_found": crop,
            "price": price,
            "detected_lang": detected_lang,
            "next_state": next_state
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
