import os
import json
import streamlit as st
import requests
from google import genai
from google.genai import types

# הגדרות דף
st.set_page_config(page_title="מתכון לסל | שופרסל", page_icon="🛒", layout="wide")

# ניהול מפתח API
api_key = os.environ.get("GEMINI_API_KEY")
if not api_key and "GEMINI_API_KEY" in st.secrets:
    api_key = st.secrets["GEMINI_API_KEY"]

if not api_key:
    api_key = st.sidebar.text_input("הזן Gemini API Key:", type="password")

if not api_key:
    st.warning("⚠️ יש להזין מפתח Gemini API בסרגל הצד כדי להמשיך.")
    st.stop()

client = genai.Client(api_key=api_key)

# חילוץ מצרכים
def extract_ingredients(recipe_text: str) -> list[dict]:
    prompt = f"""
    אתה מנוע חילוץ מצרכים חכם לסופרמרקט ישראלי (שופרסל).
    קבל את טקסט המתכון וחלץ ממנו רשימה של מוצרים לקנייה.

    כללים:
    1. המר כל מצרך לשם מוצר מדף סטנדרטי (למשל: "2 שיני שום" -> search_term: "שום", "כוס שמן זית" -> search_term: "שמן זית").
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
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        ),
    )
    return json.loads(response.text)

# חיפוש בשופרסל
def search_shufersal(term: str) -> dict | None:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*"
    }
    encoded_query = requests.utils.quote(term)
    url = f"https://www.shufersal.co.il/online/he/A/search/results?q={encoded_query}"
    
    try:
        res = requests.get(url, headers=headers, timeout=8)
        if res.status_code == 200:
            data = res.json()
            results = data.get("results", [])
            if results:
                item = results[0]
                price_val = item.get("price", {}).get("value", 0.0)
                price_str = item.get("price", {}).get("formattedValue", f"₪{price_val}")
                img_url = item.get("images", [{}])[0].get("url", "")
                if img_url and not img_url.startswith("http"):
                    img_url = f"https://www.shufersal.co.il{img_url}"
                
                return {
                    "name": item.get("name"),
                    "code": item.get("code"),
                    "price_str": price_str,
                    "price_val": float(price_val) if price_val else 0.0,
                    "image": img_url,
                    "url": f"https://www.shufersal.co.il/online/he/p/{item.get('code')}"
                }
    except Exception:
        pass
    return None

# ממשק
st.title("🛒 ממתכון לעגלת שופרסל")
st.markdown("מדביקים טקסט של מתכון (מאינסטגרם / טיקטוק) ומקבלים רשימת מוצרים מוכנה עם מחירים וקישורים.")

recipe_input = st.text_area(
    "הדבק כאן את תיאור הסרטון / טקסט המתכון:",
    height=150,
    placeholder="לדוגמה:\nפסטה ברוטב עגבניות:\n- חבילת פסטה פנה\n- 1 פחית עגבניות מרוסקות מוטי\n- שמנת לבישול\n- 3 שיני שום"
)

if st.button("🚀 הפק רשימת קניות בשופרסל", type="primary"):
    if not recipe_input.strip():
        st.error("נא להזין טקסט מתכון.")
    else:
        with st.spinner("🤖 מחלץ מצרכים בעזרת AI..."):
            try:
                ingredients = extract_ingredients(recipe_input)
            except Exception as e:
                st.error(f"שגיאה בחילוץ: {e}")
                ingredients = []

        if ingredients:
            st.info(f"נמצאו {len(ingredients)} מצרכים. מחפש בשופרסל...")
            
            cart_items = []
            total_price = 0.0

            progress = st.progress(0)
            for idx, item in enumerate(ingredients):
                search_term = item.get("search_term", "")
                match = search_shufersal(search_term)
                
                cart_items.append({
                    "original": item.get("original_item", search_term),
                    "search_term": search_term,
                    "quantity": item.get("quantity", ""),
                    "match": match
                })
                if match:
                    total_price += match["price_val"]
                progress.progress((idx + 1) / len(ingredients))

            st.divider()
            col_a, col_b = st.columns([2, 1])
            with col_a:
                st.subheader("📋 סל הקניות שלך")
            with col_b:
                st.metric("סה\"כ משוער לסל", f"₪{total_price:.2f}")

            for item in cart_items:
                match = item["match"]
                with st.container():
                    col_img, col_det, col_btn = st.columns([1, 3, 1])
                    with col_img:
                        if match and match["image"]:
                            st.image(match["image"], width=80)
                        else:
                            st.write("📦")
                    with col_det:
                        st.markdown(f"**מצרך:** {item['original']} *(כמות: {item['quantity']})*")
                        if match:
                            st.markdown(f"**נמצא בשופרסל:** {match['name']}")
                            st.caption(f"מחיר: **{match['price_str']}**")
                        else:
                            st.warning(f"לא נמצא מוצר עבור '{item['search_term']}'")
                    with col_btn:
                        if match:
                            st.link_button("פתח מוצר ↗", match["url"])
                    st.divider()
