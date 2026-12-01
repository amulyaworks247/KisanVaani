import os
import re
import json
import tempfile
from flask import Flask, request, jsonify, send_file
from google import genai
app = Flask(__name__)
# =========================
# Gemini Setup
# =========================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(
    api_key=GEMINI_API_KEY
)
# =========================
# Supported Languages
# =========================
SUPPORTED_LANGUAGES = {
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "bn": "Bengali",
    "or": "Odia",
    "as": "Assamese",
    "ur": "Urdu",
    "kok": "Konkani",
    "mai": "Maithili",
    "sa": "Sanskrit",
    "sd": "Sindhi",
    "ne": "Nepali",
    "mni": "Manipuri",
    "bho": "Bhojpuri",
    "doi": "Dogri",
    "sat": "Santali",
    "ks": "Kashmiri",
    "brx": "Bodo",
    "gom": "Konkani",
    "lus": "Mizo",
    "tcy": "Tulu",
    "raj": "Rajasthani",
    "en": "English"
}
# =========================
# Load Crop Database
# =========================
try:
    with open("crops.json", "r", encoding="utf-8") as f:
        CROPS = json.load(f)
except Exception as e:
    print("Error loading crops.json:", e)
    CROPS = {}
# =========================
# Language Detection
# =========================
def detect_language(text, gps_lang="en"):
    if re.search(r'[\u0C00-\u0C7F]', text):
        return "te"
    if re.search(r'[\u0900-\u097F]', text):
        return "hi"
    if re.search(r'[\u0B80-\u0BFF]', text):
        return "ta"
    if re.search(r'[\u0C80-\u0CFF]', text):
        return "kn"
    return gps_lang
# =========================
# Crop Identification
# =========================
def find_crop(text):
    lower_text = text.lower()
    for crop_name, crop_data in CROPS.items():
        for alias in crop_data.get("names", []):
            if alias.lower() in lower_text:
                return crop_name, crop_data["price"]
    return None, None
# =========================
# Quantity Extraction
# =========================
def extract_quantity(text):
    numbers = re.findall(r"\d+", text)
    if numbers:
        return int(numbers[0])
    return None
# =========================
# Audio To Text (Gemini)
# =========================
def transcribe_audio(audio_path):
    try:
        print("========== AUDIO RECEIVED ==========")
        print("Path:", audio_path)
        print("Size:", os.path.getsize(audio_path))
        print("====================================")
        uploaded_file = client.files.upload(
            file=audio_path
        )
        print("UPLOAD SUCCESS")
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=[
                uploaded_file,
                "Transcribe the speech in this audio. Return only the spoken text."
            ]
        )
        print("GEMINI RESPONSE:", response.text)
        return response.text.strip()
    except Exception as e:
        print("====================================")
        print("TRANSCRIPTION ERROR")
        print(str(e))
        print("====================================")
        return "SILENT"# =========================
# Gemini Response Generator
# =========================
def generate_response(
    state,
    language_code,
    crop=None,
    price=None,
    transcript=""
):
    prompt = f"""
You are KisanVaani.
Current State:
{state}
Language:
{language_code}
Crop:
{crop}
Market Price:
{price}
User said:
{transcript}
Rules:
- Reply naturally.
- Reply ONLY in {language_code}.
- Short farmer-friendly response.
- Never use English unless language_code is en.
State Instructions:
ASK_CROP:
Tell current crop price and ask user if happy.
CONFIRM_PRICE:
Ask user Yes or No.
NEGOTIATE_PRICE:
Ask user expected price.
ASK_QUANTITY:
Ask how many kilograms user wants to sell.
DONE:
Confirm successful deal.
"""
    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        return response.text.strip()
    except Exception as e:
        print("Gemini Response Error:", e)
        return "Please try again."
# =========================
# Static Page Routes
# =========================
@app.route("/")
def home():
    return send_file("index.html")
@app.route("/health")
def health():
    print("HEALTH ROUTE HIT")
    return jsonify({
        "status": "ok"
    })
# =========================
# Main Voice Endpoint
# =========================
@app.route("/api/voice", methods=["POST"])
def process_voice():
    try:
        audio = request.files.get("audio")
        role = request.form.get(
            "role",
            "farmer"
        )
        gps_lang = request.form.get(
            "gps_lang",
            "en"
        )
        step = request.form.get(
            "step",
            "ASK_CROP"
        )
        if not audio:
            return jsonify({
                "status": "error",
                "message": "No audio file"
            }), 400
        temp_file = tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".webm"
        )
        audio.save(temp_file.name)
        print("Audio saved:", temp_file.name)
        print("Audio file size:", os.path.getsize(temp_file.name))
        transcript = transcribe_audio(
            temp_file.name
        )
        if transcript.upper() == "SILENT":
            return jsonify({
                "status": "success",
                "transcript": "",
                "spoken_response": "Please speak again",
                "crop_found": None,
                "price": None,
                "detected_lang": gps_lang,
                "next_state": step
            })
        final_lang = detect_language(
            transcript,
            gps_lang
        )
        crop_name, crop_price = find_crop(
            transcript
        )
        quantity = extract_quantity(
            transcript
        )
        next_state = step
        if step == "ASK_CROP":
            next_state = "CONFIRM_PRICE"
        elif step == "CONFIRM_PRICE":
            positive = [
                "yes",
                "haan",
                "ha",
                "avunu",
                "హా",
                "అవును",
                "ಹೌದು"
            ]
            transcript_lower = transcript.lower()
            if any(word in transcript_lower for word in positive):
                next_state = "ASK_QUANTITY"
            else:
                next_state = "NEGOTIATE_PRICE"
        elif step == "NEGOTIATE_PRICE":
            next_state = "DONE"
        elif step == "ASK_QUANTITY":
            next_state = "DONE"
        response_text = generate_response(
            next_state,
            final_lang,
            crop_name,
            crop_price,
            transcript
        )
        total_amount = None
        if quantity and crop_price:
            total_amount = quantity * crop_price
        return jsonify({
            "status": "success",
            "role": role,
            "transcript": transcript,
            "spoken_response": response_text,
            "crop_found": crop_name,
            "price": crop_price,
            "quantity": quantity,
            "total_amount": total_amount,
            "detected_lang": final_lang,
            "next_state": next_state
        })
    except Exception as e:
        print("Server Error:", e)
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
