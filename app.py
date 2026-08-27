import os
import json
import streamlit as st
import urllib.parse
from google import genai
from google.genai import types

st.set_page_config(page_title="מתכון לסל | שופרסל", page_icon="🛒", layout="wide")

# ניהול מפתח API
api_key = os.environ.get("GEMINI_API_KEY")
if not api_key and "GEMINI_API_KEY" in st.secrets:
    api_key = st.secrets["GEMINI_API_KEY"]

if not api_key:
    api_key = st.sidebar.text_input("הזן Gemini API Key:", type="password")

if not api_key:
    st.warning("⚠️ יש להזין מפתח Gemini API כדי להמשיך.")
    st.stop()

client = genai.Client(api_key=api_key)

# חילוץ מצרכים
def extract_ingredients(recipe_text: str) -> list[dict]:
    prompt = f"""
    אתה מנוע חילוץ מצרכים חכם לסופרמרקט ישראלי (שופרסל).
    קבל את טקסט המתכון וחלץ ממנו רשימה של מוצרים לקנייה.

    כללים:
    1. המר כל מצרך לשם מוצר מדף פשוט וברור לחיפוש (למשל: "2 שיני שום" -> "שום", "כוס שמן זית" -> "שמן זית", "450 גרם בשר טחון" -> "בשר טחון").
    2. שמור את התיאור המקורי ואת הכמות.
    3. התעלם ממים ומלח רגיל אלא אם צוין משהו מיוחד.
    4. החזר אך ורק מערך JSON תקין.

    פורמט נדרש:
    [
      {{
        "search_term": "שם המוצר לחיפוש",
        "original_item": "התיאור מהמתכון",
        "quantity": "כמות"
      }}
    ]

    טקסט המתכון:
    {recipe_text}
    """
    
    response = client.models.generate_content(
        model="gemini-3.6-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        ),
    )
    return json.loads(response.text)

# ממשק
st.title("🛒 ממתכון לעגלת שופרסל")
st.markdown("מדביקים טקסט של מתכון ומקבלים רשימת קניות ישירה לשופרסל.")

recipe_input = st.text_area(
    "הדבק כאן את תיאור הסרטון / טקסט המתכון:",
    height=150,
    placeholder="לדוגמה:\nפסטה ברוטב עגבניות:\n- חבילת פסטה פנה\n- 1 פחית עגבניות מרוסקות מוטי\n- שמנת לבישול\n- 3 שיני שום"
)

if st.button("🚀 הפק רשימת קניות לשופרסל", type="primary"):
    if not recipe_input.strip():
        st.error("נא להזין טקסט מתכון.")
    else:
        with st.spinner("🤖 מנתח מתכון ומכין רשימת קניות..."):
            try:
                ingredients = extract_ingredients(recipe_input)
            except Exception as e:
                st.error(f"שגיאה בניתוח: {e}")
                ingredients = []

        if ingredients:
            st.success(f"נמצאו {len(ingredients)} מצרכים להזמנה!")
            st.divider()

            for item in ingredients:
                search_term = item.get("search_term", "")
                original = item.get("original_item", search_term)
                qty = item.get("quantity", "")
                
                # קישור ישיר לחיפוש המוצר בשופרסל
                encoded_term = urllib.parse.quote(search_term)
                shufersal_search_url = f"https://www.shufersal.co.il/online/he/search?text={encoded_term}"

                with st.container():
                    col_info, col_btn = st.columns([3, 1])
                    with col_info:
                        st.markdown(f"🛒 **{search_term}**")
                        st.caption(f"מקור מהמתכון: {original} | כמות נדרשת: **{qty}**")
                    with col_btn:
                        st.link_button(f"חפש '{search_term}' בשופרסל ↗", shufersal_search_url)
                    st.divider()
