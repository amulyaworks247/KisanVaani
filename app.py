from flask import Flask, render_template, request, jsonify
import json
import os
import re
from werkzeug.utils import secure_filename
from google import genai
from google.genai import types

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def load_database():
    with open('crops.json', 'r', encoding='utf-8') as file:
        return json.load(file)

CROP_DATABASE = load_database()

# ⚠️ PASTE YOUR GEMINI API KEY HERE INSIDE THE QUOTES ⚠️
GEMINI_API_KEY = "AQ.Ab8RN6IJjVhv7lh7-oDRFtKjewBbSw5wpQXbFS9XYV4TQ5gUJQ" 

client = genai.Client(api_key=GEMINI_API_KEY)

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/voice', methods=['POST'])
def process_voice():
    if 'audio' not in request.files:
        return jsonify({"status": "error", "spoken_response": "No audio found", "detected_lang": "en", "crop_found": "ERROR"}), 400
        
    audio_file = request.files['audio']
    user_role = request.form.get('role', 'seller')
    gps_lang = request.form.get('gps_lang', 'en')
    step = request.form.get('step', 'ASK_CROP')
    
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(audio_file.filename))
    audio_file.save(filepath)

    if GEMINI_API_KEY == "AIzaSyB-your-actual-key-here":
        if os.path.exists(filepath): os.remove(filepath)
        return jsonify({"status": "error", "spoken_response": "System error: Gemini API Key is missing.", "detected_lang": gps_lang, "crop_found": "ERROR"})

    # 1. TRANSCRIPTION (Force Gemini to hear naturally)
    try:
        with open(filepath, "rb") as f:
            audio_data = f.read()
        
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[
                types.Part.from_bytes(data=audio_data, mime_type='audio/wav'),
                'Transcribe this audio exactly as spoken. If it is silent, reply with "SILENT".'
            ]
        )
        user_text = response.text.strip()
    except Exception as e:
        if os.path.exists(filepath): os.remove(filepath)
        return jsonify({"status": "error", "spoken_response": "Network error. Try again.", "detected_lang": gps_lang, "crop_found": "ERROR"})
    
    if os.path.exists(filepath): os.remove(filepath) 

    # 2. LANGUAGE FALLBACK (If AI hears nothing, use GPS!)
    final_lang = gps_lang 
    
    # If they actually spoke, detect the script
    if re.search(r'[\u0C00-\u0C7F]', user_text): final_lang = "te" 
    elif re.search(r'[\u0B80-\u0BFF]', user_text): final_lang = "ta" 
    elif re.search(r'[\u0C80-\u0CFF]', user_text): final_lang = "kn" 
    elif re.search(r'[\u0D00-\u0D7F]', user_text): final_lang = "ml" 
    elif re.search(r'[\u0980-\u09FF]', user_text): final_lang = "bn" 
    elif re.search(r'[\u0A80-\u0AFF]', user_text): final_lang = "gu" 
    elif re.search(r'[\u0A00-\u0A7F]', user_text): final_lang = "pa" 
    elif re.search(r'[\u0B00-\u0B7F]', user_text): final_lang = "or" 
    elif re.search(r'[\u0600-\u06FF]', user_text): final_lang = "ur" 
    elif re.search(r'[\u0900-\u097F]', user_text): final_lang = "hi" 

    lower_text = user_text.lower()
    response_text = ""
    crop_found = None
    price = 0
    local_crop_name = ""
    
    def ask_gemini(prompt):
        try:
            res = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=f"You are a helpful agriculture assistant. Language code: {final_lang}. {prompt}. Reply ONLY with the spoken sentence in the requested language, no extra text."
            )
            return res.text.strip()
        except Exception as e:
            return "AI Error. Please try again."

    # 3. PROCESS LOGIC
    if "SILENT" in user_text or len(user_text) < 2:
        # If no audio was heard, ask them to speak again IN THEIR GPS LANGUAGE
        response_text = ask_gemini("Say: 'I couldn't hear you. Please tap the mic and speak again.'")
        return jsonify({"status": "success", "spoken_response": response_text, "transcript": "Nothing heard", "crop_display": "Error", "price": 0, "detected_lang": final_lang, "crop_found": "ERROR"})

    if step == "ASK_CROP":
        for key, details in CROP_DATABASE.items():
            for name in details["names"]:
                if name in lower_text:
                    crop_found = key.capitalize()
                    price = details["price"]
                    local_crop_name = name
                    break
            if crop_found: break

        if crop_found:
            if user_role == "seller":
                response_text = ask_gemini(f"Ask the user if they are happy with the price {price} for {local_crop_name}. Say: 'The price for X is Y rupees. Are you happy? Say Yes to accept, or No to negotiate.'")
            else:
                response_text = ask_gemini(f"Say: 'Connecting you to a farmer for {local_crop_name}.'")
        else:
            response_text = ask_gemini("Say: 'I couldn't find that crop. Please say the crop name again.'")
            
    elif step == "CONFIRM_PRICE":
        if any(word in lower_text for word in ["yes", "haan", "avunu", "houdu", "sare", "ok", "sell", "ha", "han", "aama", "ho", "theek"]):
            response_text = ask_gemini("Ask the user: 'How many kilos do you want to sell?'")
            crop_found = "CONFIRMED_PRICE"
        else:
            response_text = ask_gemini("Ask the user: 'What is your asking price?'")
            crop_found = "NEGOTIATE"

    elif step == "NEGOTIATE_PRICE":
        response_text = ask_gemini("Say: 'Your offer has been sent to the buyer. We will notify you if they accept.'")
        crop_found = "NEGOTIATED"

    elif step == "ASK_QUANTITY":
        numbers = re.findall(r'\d+', lower_text)
        qty = int(numbers[0]) if numbers else 10
        word_to_num = {"one":1, "two":2, "three":3, "four":4, "five":5, "ten":10, "twenty":20, "fifty":50, "hundred":100}
        for word, num in word_to_num.items():
            if word in lower_text: qty = num
            
        response_text = ask_gemini(f"Say: 'Deal confirmed for {qty} kilos. Connecting you to the buyer now.'")
        crop_found = "DONE"
        
        return jsonify({
            "status": "success", "spoken_response": response_text, "transcript": user_text,
            "crop_display": local_crop_name, "price": price, "detected_lang": final_lang, 
            "crop_found": crop_found, "extracted_qty": qty
        })

    return jsonify({
        "status": "success", "spoken_response": response_text, "transcript": user_text,
        "crop_display": local_crop_name if crop_found not in ["CONFIRMED_PRICE", "NEGOTIATE", "NEGOTIATED", "DONE"] else crop_found,
        "price": price, "detected_lang": final_lang, "crop_found": crop_found
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
