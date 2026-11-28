from flask import Flask, render_template, request, jsonify
import json
import re

app = Flask(__name__)

def load_database():
    with open('crops.json', 'r', encoding='utf-8') as file:
        return json.load(file)

CROP_DATABASE = load_database()

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/voice', methods=['POST'])
def process_voice():
    data = request.json
    user_text = data.get('text', '').lower()
    user_role = data.get('role', 'seller')
    gps_lang = data.get('gps_lang', 'en')
    step = data.get('step', 'ASK_CROP')
    
    response_text = ""
    crop_found = None
    price = 0
    local_crop_name = ""
    final_lang = gps_lang 

    # THE LANGUAGE PIVOT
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

    if step == "ASK_CROP":
        for key, details in CROP_DATABASE.items():
            for name in details["names"]:
                if name in user_text:
                    crop_found = key.capitalize()
                    price = details["price"]
                    local_crop_name = name
                    break
            if crop_found: break

        if crop_found:
            if user_role == "seller":
                if final_lang == "te": response_text = f"{local_crop_name} ధర {price} రూపాయలు. ఈ ధరతో మీరు సంతృప్తి చెందారా? అవును అంటే డీల్, కాదు అంటే నెగోషియేట్ చేయండి."
                elif final_lang == "kn": response_text = f"{local_crop_name} ಬೆಲೆ {price} ರೂಪಾಯಿ. ಈ ಬೆಲೆ ಒಪ್ಪಿಗೆಯೇ? ಹೌದು ಎಂದರೆ ಡೀಲ್, ಇಲ್ಲ ಎಂದರೆ ಮಾತುಕತೆ ನಡೆಸಿ."
                elif final_lang == "hi": response_text = f"{local_crop_name} का भाव {price} रुपये है। क्या आप इस कीमत से खुश हैं? हाँ तो डील, नहीं तो मोलभाव करें।"
                elif final_lang == "ta": response_text = f"{local_crop_name} விலை {price} ரூபாய். சரி என்றால் டீல், இல்லை என்றால் பேச்சுவார்த்தை."
                else: response_text = f"The price for {local_crop_name} is {price} rupees. Are you happy? Say Yes to accept, or No to negotiate."
            else:
                response_text = f"Connecting you to a farmer for {local_crop_name}."
        else:
            response_text = "Crop not found. Please say the crop name again."
            
    elif step == "CONFIRM_PRICE":
        if any(word in user_text for word in ["yes", "haan", "avunu", "houdu", "sare", "ok", "sell", "ha", "han", "aama", "ho"]):
            if final_lang == "te": response_text = f"ఎంత బరువు అమ్మాలనుకుంటున్నారు?"
            elif final_lang == "kn": response_text = f"ಎಷ್ಟು ಪ್ರಮಾಣ ಮಾರಾಟ ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?"
            elif final_lang == "hi": response_text = f"आप कितना वजन बेचना चाहते हैं?"
            else: response_text = "How many kilos do you want to sell?"
            crop_found = "CONFIRMED_PRICE"
        else:
            # USER SAID NO -> MOVE TO NEGOTIATION
            if final_lang == "te": response_text = "మీరు ఎంత ధర కోరుతున్నారు? దయచేసి చెప్పండి."
            elif final_lang == "kn": response_text = f"ನೀವು ಎಷ್ಟು ಬೆಲೆ ಕೇಳುತ್ತೀರಿ? ದಯವಿಟ್ಟು ಹೇಳಿ."
            elif final_lang == "hi": response_text = f"आप कितनी कीमत चाहते हैं? कृपया बताएं।"
            else: response_text = "What is your asking price? Please say the amount."
            crop_found = "NEGOTIATE"

    elif step == "NEGOTIATE_PRICE":
        # In a real app, we would parse the number. For prototype, we assume they spoke a price.
        if final_lang == "te": response_text = f"మీ ఆఫర్ పంపబడింది. కొనుగోలుదారు ఆమోదించినట్లయితే మేము మీకు తెలియజేస్తాము."
        elif final_lang == "kn": response_text = f"ನಿಮ್ಮ ಆಫರ್ ಕಳುಹಿಸಲಾಗಿದೆ. ಖರೀದಿದಾರರು ಒಪ್ಪಿದರೆ ನಾವು ನಿಮಗೆ ತಿಳಿಸುತ್ತೇವೆ."
        elif final_lang == "hi": response_text = f"आपका ऑफर भेज दिया गया है। अगर खरीदार मान जाता है तो हम आपको सूचित करेंगे।"
        else: response_text = "Your offer has been sent to the buyer. We will notify you if they accept."
        crop_found = "NEGOTIATED"

    elif step == "ASK_QUANTITY":
        if final_lang == "te": response_text = f"డీల్ ఖరారైంది. మేము మిమ్మల్ని కొనుగోలుదారుడితో కలుపుతున్నాము."
        elif final_lang == "kn": response_text = f"ಒಪ್ಪಂದ ಖಚಿತವಾಗಿದೆ. ಖರೀದಿದಾರರೊಂದಿಗೆ ಸಂಪರ್ಕಿಸುತ್ತಿದ್ದೇವೆ."
        elif final_lang == "hi": response_text = f"सौदा पक्का हुआ। हम आपको खरीदार से जोड़ रहे हैं।"
        else: response_text = "Deal confirmed. Connecting you to the buyer now."
        crop_found = "DONE"

    return jsonify({
        "status": "success",
        "spoken_response": response_text,
        "crop_display": local_crop_name if crop_found not in ["CONFIRMED_PRICE", "NEGOTIATE", "NEGOTIATED", "DONE"] else crop_found,
        "price": price,
        "detected_lang": final_lang,
        "crop_found": crop_found
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
