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

    # 28-LANGUAGE PIVOT DETECTION
    if re.search(r'[\u0C00-\u0C7F]', user_text): final_lang = "te" # Telugu
    elif re.search(r'[\u0B80-\u0BFF]', user_text): final_lang = "ta" # Tamil
    elif re.search(r'[\u0C80-\u0CFF]', user_text): final_lang = "kn" # Kannada
    elif re.search(r'[\u0D00-\u0D7F]', user_text): final_lang = "ml" # Malayalam
    elif re.search(r'[\u0980-\u09FF]', user_text): final_lang = "bn" # Bengali/Assamese
    elif re.search(r'[\u0A80-\u0AFF]', user_text): final_lang = "gu" # Gujarati
    elif re.search(r'[\u0A00-\u0A7F]', user_text): final_lang = "pa" # Punjabi
    elif re.search(r'[\u0B00-\u0B7F]', user_text): final_lang = "or" # Odia
    elif re.search(r'[\u0600-\u06FF]', user_text): final_lang = "ur" # Urdu
    elif re.search(r'[\u0900-\u097F]', user_text): final_lang = "hi" # Hindi/Marathi/others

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
                if final_lang == "te": response_text = f"{local_crop_name} ధర {price} రూపాయలు. ఈ ధరతో మీరు సంతృప్తి చెందారా? అవును అంటే డీల్, కాదు అంటే మీ ధర చెప్పండి."
                elif final_lang == "kn": response_text = f"{local_crop_name} ಬೆಲೆ {price} ರೂಪಾಯಿ. ಈ ಬೆಲೆ ಒಪ್ಪಿಗೆಯೇ? ಹೌದು ಎಂದರೆ ಡೀಲ್, ಇಲ್ಲ ಎಂದರೆ ನಿಮ್ಮ ಬೆಲೆ ಹೇಳಿ."
                elif final_lang == "hi": response_text = f"{local_crop_name} का भाव {price} रुपये है। क्या आप इस कीमत से खुश हैं? हाँ तो डील, नहीं तो अपनी कीमत बताएं।"
                elif final_lang == "ta": response_text = f"{local_crop_name} விலை {price} ரூபாய். சரி என்றால் டீல், இல்லை என்றால் உங்கள் விலையைச் சொல்லுங்கள்."
                elif final_lang == "ml": response_text = f"{local_crop_name} വില {price} രൂപയാണ്. ഈ വില ശരിയാണോ? അതെ എന്ന് പറഞ്ഞാൽ ഡീൽ, അല്ലെങ്കിൽ നിങ്ങളുടെ വില പറയുക."
                elif final_lang == "pa": response_text = f"{local_crop_name} ਦੀ ਕੀਮਤ {price} ਰੁਪਏ ਹੈ। ਕੀ ਤੁਸੀਂ ਇਸ ਕੀਮਤ ਤੋਂ ਖੁਸ਼ ਹੋ? ਹਾਂ ਤਾਂ ਡੀਲ, ਨਹੀਂ ਤਾਂ ਆਪਣੀ ਕੀਮਤ ਦੱਸੋ।"
                elif final_lang == "or": response_text = f"{local_crop_name} ର ମୂଲ୍ୟ {price} ଟଙ୍କା। ଆପଣ ଏହି ମୂଲ୍ୟରେ ସନ୍ତୁଷ୍ଟ କି? ହଁ ହେଲେ ଡିଲ, ନା ହେଲେ ଆପଣଙ୍କ ମୂଲ୍ୟ କୁହନ୍ତୁ |"
                elif final_lang == "gu": response_text = f"{local_crop_name} નો ભાવ {price} રૂપિયા છે. શું તમે આ ભાવથી ખુશ છો? હા તો ડીલ, નહીં તો તમારો ભાવ કહો."
                elif final_lang == "bn": response_text = f"{local_crop_name} এর দাম {price} টাকা। আপনি কি খুশি? হ্যাঁ মানে ডিল, না মানে আপনার দাম বলুন।"
                elif final_lang == "ur": response_text = f"{local_crop_name} کی قیمت {price} روپے ہے۔ کیا آپ خوش ہیں؟ ہاں تو ڈیل، نہیں تو اپنی قیمت بتائیں۔"
                else: response_text = f"The price for {local_crop_name} is {price} rupees. Are you happy? Say Yes to accept, or No to negotiate."
            else:
                response_text = f"Connecting you to a farmer for {local_crop_name}."
        else:
            response_text = "Crop not found. Please say the crop name again."
            
    elif step == "CONFIRM_PRICE":
        if any(word in user_text for word in ["yes", "haan", "avunu", "houdu", "sare", "ok", "sell", "ha", "han", "aama", "ho", "haan ji", "theek hai"]):
            if final_lang == "te": response_text = f"ఎంత బరువు అమ్మాలనుకుంటున్నారు?"
            elif final_lang == "kn": response_text = f"ಎಷ್ಟು ಪ್ರಮಾಣ ಮಾರಾಟ ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?"
            elif final_lang == "hi": response_text = f"आप कितना वजन बेचना चाहते हैं?"
            elif final_lang == "ta": response_text = f"எவ்வளவு எடை விற்க விரும்புகிறீர்கள்?"
            elif final_lang == "ml": response_text = f"എത്ര തൂക്കം വിൽക്കാൻ ആഗ്രഹിക്കുന്നു?"
            elif final_lang == "pa": response_text = f"ਤੁਸੀਂ ਕਿੰਨਾ ਭਾਰ ਵੇਚਣਾ ਚਾਹੁੰਦੇ ਹੋ?"
            elif final_lang == "or": response_text = f"ଆପଣ କେତେ ଓଜନ ବିକ୍ରି କରିବାକୁ ଚାହାଁନ୍ତି?"
            elif final_lang == "gu": response_text = f"તમે કેટલું વજન વેચવા માંગો છો?"
            elif final_lang == "bn": response_text = f"আপনি কত ওজন বিক্রি করতে চান?"
            elif final_lang == "ur": response_text = f"آپ کتنا وزن بیچنا چاہتے ہیں؟"
            else: response_text = "How many kilos do you want to sell?"
            crop_found = "CONFIRMED_PRICE"
        else:
            # USER SAID NO -> NEGOTIATE
            if final_lang == "te": response_text = "మీరు ఎంత ధర కోరుతున్నారు? దయచేసి చెప్పండి."
            elif final_lang == "kn": response_text = f"ನೀವು ಎಷ್ಟು ಬೆಲೆ ಕೇಳುತ್ತೀರಿ? ದಯವಿಟ್ಟು ಹೇಳಿ."
            elif final_lang == "hi": response_text = f"आप कितनी कीमत चाहते हैं? कृपया बताएं।"
            elif final_lang == "ta": response_text = f"நீங்கள் என்ன விலை கேட்கிறீர்கள்? சொல்லுங்கள்."
            elif final_lang == "ml": response_text = f"നിങ്ങൾ എത്ര വില പറയുന്നു? പറയുക."
            elif final_lang == "pa": response_text = f"ਤੁਸੀਂ ਕੀਮਤ ਕੀ ਚਾਹੁੰਦੇ ਹੋ? ਦੱਸੋ।"
            elif final_lang == "or": response_text = f"ଆପଣ କେତେ ମୂଲ୍ୟ ଚାହାଁନ୍ତି? କୁହନ୍ତୁ |"
            elif final_lang == "gu": response_text = f"તમે કેટલી કિંમત માંગો છો? જણાવો."
            elif final_lang == "bn": response_text = f"আপনি কত দাম চান? বলুন।"
            elif final_lang == "ur": response_text = f"آپ کتنی قیمت چاہتے ہیں؟ بتائیں۔"
            else: response_text = "What is your asking price? Please say the amount."
            crop_found = "NEGOTIATE"

    elif step == "NEGOTIATE_PRICE":
        if final_lang == "te": response_text = f"మీ ఆఫర్ పంపబడింది. కొనుగోలుదారు ఆమోదించినట్లయితే మేము మీకు తెలియజేస్తాము."
        elif final_lang == "kn": response_text = f"ನಿಮ್ಮ ಆಫರ್ ಕಳುಹಿಸಲಾಗಿದೆ. ಖರೀದಿದಾರರು ಒಪ್ಪಿದರೆ ನಾವು ನಿಮಗೆ ತಿಳಿಸುತ್ತೇವೆ."
        elif final_lang == "hi": response_text = f"आपका ऑफर भेज दिया गया है। अगर खरीदार मान जाता है तो हम आपको सूचित करेंगे।"
        elif final_lang == "ta": response_text = f"உங்கள் சலுகை அனுப்பப்பட்டது. வாங்குபவர் ஒப்புக்கொண்டால் தெரிவிக்கிறோம்."
        elif final_lang == "ml": response_text = f"നിങ്ങളുടെ ഓഫർ അയച്ചു. വാങ്ങുന്നയാൾ സമ്മതിച്ചാൽ ഞങ്ങൾ അറിയിക്കും."
        elif final_lang == "pa": response_text = f"ਤੁਹਾਡਾ ਆਫਰ ਭੇਜ ਦਿੱਤਾ ਗਿਆ ਹੈ। ਜੇ ਖਰੀਦਦਾਰ ਮੰਨ ਗਿਆ ਤਾਂ ਸੂਚਿਤ ਕਰਾਂਗੇ।"
        elif final_lang == "or": response_text = f"ଆପଣଙ୍କ ଅଫର ପଠାଯାଇଛି | କ୍ରେତା ରାଜି ହେଲେ ଆମେ ଜଣାଇବୁ |"
        elif final_lang == "gu": response_text = f"તમારી ઓફર મોકલાઈ ગઈ છે. ખરીદનાર માની જાય તો જાણ કરીશું."
        elif final_lang == "bn": response_text = f"আপনার অফার পাঠানো হয়েছে। ক্রেতা রাজি হলে জানাবো।"
        elif final_lang == "ur": response_text = f"آپ کی پیشکش بھیج دی گئی ہے۔ خریدار مان جائے تو اطلاع دیں گے۔"
        else: response_text = "Your offer has been sent to the buyer. We will notify you if they accept."
        crop_found = "NEGOTIATED"

    elif step == "ASK_QUANTITY":
        if final_lang == "te": response_text = f"డీల్ ఖరారైంది. మేము మిమ్మల్ని కొనుగోలుదారుడితో కలుపుతున్నాము."
        elif final_lang == "kn": response_text = f"ಒಪ್ಪಂದ ಖಚಿತವಾಗಿದೆ. ಖರೀದಿದಾರರೊಂದಿಗೆ ಸಂಪರ್ಕಿಸುತ್ತಿದ್ದೇವೆ."
        elif final_lang == "hi": response_text = f"सौदा पक्का हुआ। हम आपको खरीदार से जोड़ रहे हैं।"
        elif final_lang == "ta": response_text = f"ஒப்பந்தம் உறுதி. வாங்குபவருடன் இணைக்கிறோம்."
        elif final_lang == "ml": response_text = f"കരാർ ഉറപ്പായി. വാങ്ങുന്നയാളുമായി ബന്ധിപ്പിക്കുന്നു."
        elif final_lang == "pa": response_text = f"ਸੌਦਾ ਪੱਕਾ ਹੋਇਆ। ਖਰੀਦਦਾਰ ਨਾਲ ਜੋੜ ਰਹੇ ਹਾਂ।"
        elif final_lang == "or": response_text = f"ଚୁକ୍ତି ହୋଇଗଲା | କ୍ରେତା ସହିତ ସଂଯୋଗ କରୁଛୁ |"
        elif final_lang == "gu": response_text = f"સોદો નક્કી થયો. ખરીદનાર સાથે જોડી રહ્યા છીએ."
        elif final_lang == "bn": response_text = f"চুক্তি সম্পন্ন হয়েছে। ক্রেতার সাথে সংযুক্ত করা হচ্ছে।"
        elif final_lang == "ur": response_text = f"سودا طے پا گیا۔ خریدار سے جوڑ رہے ہیں۔"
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
