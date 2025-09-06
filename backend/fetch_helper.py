import requests
import os
import openai
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

OPENAI_KEY = os.getenv("OPENAI_API_KEY")
if OPENAI_KEY:
    openai.api_key = OPENAI_KEY
WIKI_SUMMARY_API = "https://en.wikipedia.org/api/rest_v1/page/summary/{}"
PLACEHOLDER_LOGO = "https://via.placeholder.com/128?text=Tool"

def fetch_wikipedia_summary(term):
    """Return (summary, thumbnail_url) or (None, None)."""
    try:
        url = WIKI_SUMMARY_API.format(quote(term))
        r = requests.get(url, timeout=6)
        if r.status_code == 200:
            data = r.json()
            summary = data.get("extract")
            thumb = None
            if data.get("thumbnail"):
                thumb = data["thumbnail"].get("source")
            return summary, thumb
    except Exception:
        pass
    return None, None

def truncate_to_n_words(text, n=50):
    words = text.split()
    if len(words) <= n:
        return text
    truncated = ' '.join(words[:n])
    if truncated[-1] not in '.!?':
        truncated += '...'
    return truncated

def rewrite_to_50_words_with_ai(text, term=None):
    """If OPENAI_KEY not set, fall back to truncation."""
    if not OPENAI_KEY:
        return truncate_to_n_words(text, 50)
    try:
        prompt = (
            f"Rewrite the following text into a concise, technical description of about 50 words. "
            f"for the term '{term}':\n\n{text}"
        )
        resp = openai.ChatCompletion.create(
            model="get-40-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=120,
        )
        content = resp.choices[0].message["content"].strip()
        return content
    except Exception:
        return truncate_to_n_words(text, 50)
    
def generate_50_word_description_with_ai(term):
    """When no DB/wiki info found - ask AI directly to explain term in 50 words."""
    if not OPENAI_KEY:
        return f"No local info. Please provide an OpenAI API key to generate description for '{term}'."
    try:
        prompt = f"Explain '{term}' in exactly fifty words for a technical audience."
        resp = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=120,
        )
        content = resp.choices[0].message["content"].strip()
        return content
    except Exception as e:
        return f"AI lookup failed: {e}"