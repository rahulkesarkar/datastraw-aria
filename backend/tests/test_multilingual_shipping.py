from app.services.call_records import detect_intent, detect_language


def test_hindi_shipping_question():
    text = "मेरा ऑर्डर ₹399 का है, इस पर डिलीवरी चार्ज कितना लगेगा?"
    assert detect_intent(text) == "SHIPPING_POLICY"
    assert detect_language(text, "Auto-detect") == "Hindi"


def test_hinglish_shipping_question():
    text = "Mera order 399 rupees ka hai, delivery charge kitna lagega?"
    assert detect_intent(text) == "SHIPPING_POLICY"
    assert detect_language(text, "Auto-detect") == "Hinglish"
