import google.generativeai as genai

# Gemini API
GEMINI_API_KEY = "AIzaSyC_0AG7RLXOC6iMQzvmCuZkLtMmKECAjHE"
genai.configure(api_key=GEMINI_API_KEY)

try:
    model = genai.GenerativeModel('gemini-1.5-flash')
    response = model.generate_content("Say 'Hello World' in 5 words or less.")
    print("Gemini API works!")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Gemini API error: {e}")
    # Try alternative model
    try:
        model = genai.GenerativeModel('gemini-1.5-pro')
        response = model.generate_content("Say 'Hello World' in 5 words or less.")
        print("Gemini API works with gemini-1.5-pro!")
        print(f"Response: {response.text}")
    except Exception as e2:
        print(f"Gemini API error with alternative model: {e2}")
