# --- Imports ---
import os
import json
from datetime import datetime
import chainlit as cl
import google.generativeai as genai

# --- Gemini Setup ---
genai.configure(api_key="")  # Replace with your actual Gemini API key
text_model = genai.GenerativeModel("gemini-1.5-flash-latest")
image_model = genai.GenerativeModel("gemini-1.5-pro-latest")
chat = text_model.start_chat()

# --- First Aid Checker ---
def needs_first_aid_check(user_input: str, lang: str) -> bool:
    try:
        prompt = f"""
This message is written in {lang}:

\"{user_input}\"

Based on this, does the user need basic first aid (like bleeding, burns, cuts, wounds, injuries, dizziness, swelling, chest pain, etc.)?

Reply only **Yes** or **No**. No extra explanation.
"""
        result = text_model.generate_content(prompt)
        return "yes" in result.text.strip().lower()
    except:
        return False

# --- Chat start ---
@cl.on_chat_start
async def start():
    name = cl.user_session.get("username")
    if name:
        cl.user_session.set("name_used", False)
        name_display = "friend" if name.lower() in ["unknown", "input"] else name
        await cl.Message(f"Welcome back, {name_display}! 😊 How are you feeling today?").send()
    else:
        await cl.Message("👋 Hi!, How can I help you today?").send()

# --- On each message ---
@cl.on_message
async def on_message(message: cl.Message):
    user_input = message.content.strip()
    lower_input = user_input.lower()

    # --- First Aid Check before name extraction ---
    if not cl.user_session.get("username"):
        try:
            lang_detect = text_model.generate_content(
                f"Detect the language of this message: '{user_input}'. Reply with the language name only."
            )
            detected_lang = lang_detect.text.strip().lower()
        except:
            detected_lang = "english"

        if detected_lang == "hinglish":
            language_to_use = "Hindi"
        else:
            language_to_use = detected_lang.capitalize()

        if needs_first_aid_check(user_input, language_to_use):
            prompt = f"""
You are a multilingual AI health assistant. The user said: \"{user_input}\"

Your goals:
1. Reply **only** in this language: **{language_to_use}**.
2. Use bullet points or tables if helpful.
3. Provide basic first aid instructions.
4. Keep reply short and clear.
"""
            try:
                response = chat.send_message(prompt)
                reply = response.text.strip()
            except:
                reply = "⚠️ I'm facing a glitch. Please try again in a moment."
            await cl.Message(content=reply).send()
            await cl.Message("👋 By the way, may I know your name?").send()
            return

    # --- Name extraction ---
    if not cl.user_session.get("username"):
        name_prompt = f"Extract the user's first name from this input: '{user_input}'. Reply with only the name."
        try:
            resp = text_model.generate_content(name_prompt)
            name = resp.text.strip().split()[-1]
        except:
            name = "Unknown"

        cl.user_session.set("username", name)
        cl.user_session.set("name_used", False)
        cl.user_session.set("preferred_language", None)

        name_display = "friend" if name.lower() in ["unknown", "input"] else name
        await cl.Message(f"Nice to meet you, {name_display}! 😊 How are you feeling today?").send()
        return

    name = cl.user_session.get("username")
    name_used = cl.user_session.get("name_used") or False
    preferred_lang = cl.user_session.get("preferred_language")

    # --- Detect intent for translation or language switch ---
    translate_to = None
    lang_switch = None

    if "translate this to" in lower_input:
        translate_to = lower_input.split("translate this to")[-1].strip()
    elif "talk to me in" in lower_input or "speak to me in" in lower_input:
        lang_switch = lower_input.split("in")[-1].strip().capitalize()
        cl.user_session.set("preferred_language", lang_switch)

    # --- Language Detection ---
    if not preferred_lang and not lang_switch:
        try:
            lang_detect = text_model.generate_content(
                f"Detect the language of this message: '{user_input}'. Reply with the language name only."
            )
            detected_lang = lang_detect.text.strip().lower()
        except:
            detected_lang = "english"

        if detected_lang == "hinglish":
            preferred_lang = "Hindi"
        else:
            preferred_lang = detected_lang.capitalize()
        cl.user_session.set("preferred_language", preferred_lang)

    language_to_use = lang_switch or preferred_lang

    # --- LLM First Aid Detection ---
    is_first_aid_case = needs_first_aid_check(user_input, language_to_use)
    if is_first_aid_case and "first aid" not in lower_input:
        user_input += ". Please provide basic first aid instructions first, then recommend seeing a doctor."

    # --- Prompt construction ---
    if translate_to:
        prompt = f"""
You are a helpful translator bot.
Translate this into {translate_to}:
\"{user_input}\"
"""
    elif lang_switch:
        prompt = f"You are a multilingual AI health assistant. Now speak only in {lang_switch}. User said: \"{user_input}\""
    else:
        prompt = f"""
You are a multilingual AI health assistant. The user said: \"{user_input}\"

Your goals:
1. Reply **only** in this language: **{language_to_use}**. Do NOT translate or mix English unless it's Hinglish.
2. Use bullet points or tables if it helps – avoid long paragraphs.
3. Keep replies short (3–6 lines max).
4. Add emojis naturally unless user asks not to.
5. Use the name \"{name}\" only once per session.
6. If user asks “what’s my name?”, answer correctly.
7. Provide basic first aid info or over-the-counter medicine when relevant, but suggest seeing a doctor.
8. Fix typos and handle misspellings smartly.
9. Don't say “Oops hiccup” – just recover smartly.
"""

    # --- Text-only Handling ---
    try:
        response = chat.send_message(prompt)
        reply = response.text.strip()
    except:
        reply = "⚠️ I'm facing a glitch. Please try again in a moment."

    if name.lower() in reply.lower():
        cl.user_session.set("name_used", True)


    await cl.Message(content=reply).send()
