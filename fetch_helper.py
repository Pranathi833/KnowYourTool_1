# backend/fetch_helper.py
import requests
import os
import openai
import logging
import re
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()
OPENAI_KEY = os.getenv("OPENAI_API_KEY")
if OPENAI_KEY:
    openai.api_key = OPENAI_KEY

WIKI_SUMMARY_API = "https://en.wikipedia.org/api/rest_v1/page/summary/{}"
WIKI_SEARCH_API = "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={}&format=json&utf8=1"
PLACEHOLDER_LOGO = "https://via.placeholder.com/128?text=Tool"
HEADERS = {"User-Agent": "KnowYourTool/1.0 (contact: you@example.com)"}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fetch_helper")

def _call_wikipedia_summary_for_title(title):
    """Internal: call summary endpoint for a (possibly different) title."""
    try:
        url = WIKI_SUMMARY_API.format(quote(title, safe=""))
        r = requests.get(url, timeout=6, headers=HEADERS)
        if r.status_code == 200:
            return r.json()
        # 404 or other: return None
        return None
    except Exception as e:
        logger.debug("Summary request error for %s: %s", title, e)
        return None


def fetch_wikipedia_summary(term):
    """
    Try to get a useful summary and thumbnail for `term`.
    Returns: (summary_text_or_None, thumbnail_url_or_None)
    Behavior:
      - Try direct summary endpoint for the term.
      - If result is missing or is a disambiguation, use the search API to find the best match,
        then call the summary endpoint with that match.
      - Returns (None, None) if nothing useful found.
    """
    try:
        # 1) Try summary endpoint for the exact term
        data = _call_wikipedia_summary_for_title(term)
        if data:
            # If disambiguation, fall through to search
            if data.get("type") != "disambiguation":
                extract = data.get("extract")
                # prefer originalimage, then thumbnail
                thumb = None
                if isinstance(data.get("originalimage"), dict):
                    thumb = data["originalimage"].get("source")
                if not thumb and isinstance(data.get("thumbnail"), dict):
                    thumb = data["thumbnail"].get("source")
                # If we have an extract, return it
                if extract:
                    return extract, thumb

        # 2) Either no data or disambiguation/missing extract -> use search API to find a page
        try:
            search_url = WIKI_SEARCH_API.format(quote(term, safe=""))
            sr = requests.get(search_url, timeout=6, headers=HEADERS)
            if sr.status_code == 200:
                sdata = sr.json()
                hits = sdata.get("query", {}).get("search", [])
                if hits:
                    best_title = hits[0].get("title")
                    if best_title:
                        data2 = _call_wikipedia_summary_for_title(best_title)
                        if data2:
                            extract = data2.get("extract")
                            thumb = None
                            if isinstance(data2.get("originalimage"), dict):
                                thumb = data2["originalimage"].get("source")
                            if not thumb and isinstance(data2.get("thumbnail"), dict):
                                thumb = data2["thumbnail"].get("source")
                            if extract:
                                return extract, thumb
        except Exception as e:
            logger.debug("Wikipedia search error for %s: %s", term, e)

    except Exception as e:
        logger.exception("Unexpected error fetching wikipedia summary for '%s': %s", term, e)

    return None, None

def truncate_to_n_words(text, n=50):
    """Simple safe truncation to roughly n words."""
    if not text or not isinstance(text, str):
        return ""
    words = text.split()
    if len(words) <= n:
        return text.strip()
    truncated = " ".join(words[:n]).strip()
    if truncated and truncated[-1] not in ".!?":
        truncated += "..."
    return truncated

def _safe_openai_response_to_text(resp):
    """Extract text from OpenAI ChatCompletion response robustly."""
    try:
        return resp["choices"][0]["message"]["content"].strip()
    except Exception:
        try:
            return resp.choices[0].message["content"].strip()
        except Exception:
            return None

def rewrite_to_50_words_with_ai(text, term=None):
    if not text:
        return ""
    if not OPENAI_KEY:
        return truncate_to_n_words(text, 50)
    prompt = (
        f"Rewrite the following text into a concise, technical description of about 50 words "
        f"for the term '{term}':\n\n{text}"
    )
    try:
        resp = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=160,
        )
        out = _safe_openai_response_to_text(resp)
        if out:
            return out
    except Exception as e:
        logger.warning("OpenAI rewrite failed for %s: %s", term, e)

    # fallback to truncation
    return truncate_to_n_words(text, 50)

def generate_50_word_description_with_ai(term):
    """
    Generate a ~50-word description for `term` using OpenAI. If no API key or call fails,
    returns a helpful message string.
    """
    if not term:
        return ""

    if not OPENAI_KEY:
        return f"No local info. Provide an OpenAI API key to generate a description for '{term}'."

    prompt = (
        f"Explain '{term}' in about fifty words for a technical audience. "
        "Be concise and technical, avoid filler. Provide a single paragraph."
    )
    try:
        resp = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=160,
        )
        out = _safe_openai_response_to_text(resp)
        if out:
            return out
    except Exception as e:
        logger.warning("OpenAI generate failed for %s: %s", term, e)

    return f"AI lookup failed for '{term}'."

# NEW: extract_technical_term
# -------------------------
STOPWORDS = {
    "the", "and", "is", "are", "in", "on", "about", "for", "with", "to", "a", "an", "it", "this",
    "that", "please", "tell", "me", "can", "you", "what", "which", "how", "of", "we", "i", "we're",
    "there", "they", "was", "were", "be", "by", "from", "as", "at", "or", "if", "so", "but", "do"
}

def _clean_extracted_term(s: str) -> str:
    if not s:
        return ""
    # strip surrounding quotes/newlines and extra punctuation
    s = s.strip()
    s = re.split(r"\n", s)[0]          # take first line
    s = s.strip(' "\'.,;:')           # remove common surrounding punctuation
    return s

def extract_technical_term(text: str) -> str:
    """
    Extract the main technical term from a sentence.
    - If OPENAI_KEY is available, ask the model to return only the single term.
    - Otherwise, use a heuristic: tokenization + stopword removal + pick the longest contiguous non-stopword sequence (<=4 words).
    Returns a cleaned single string (could be multi-word like 'machine learning').
    """
    if not text or not isinstance(text, str):
        return ""

    text = text.strip()
    # 1) Try OpenAI extraction if available
    if OPENAI_KEY:
        try:
            prompt = (
                "From the following sentence, extract ONLY the main technical term, tool, or technology mentioned. "
                "Reply with the single term only (no explanation, no punctuation). "
                f"Sentence: {text}"
            )
            resp = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=20,
            )
            out = _safe_openai_response_to_text(resp)
            cleaned = _clean_extracted_term(out)
            if cleaned:
                return cleaned
        except Exception as e:
            logger.debug("OpenAI extraction failed, falling back to heuristic: %s", e)

    # 2) Fallback heuristic
    # keep tokens that allow dots/plus/hash/dash (for Node.js, C++, etc.)
    tokens = re.findall(r"[A-Za-z0-9\+\.\-#]+", text)
    if not tokens:
        return text

    # Build contiguous sequences of non-stopwords
    best_seq = []
    cur_seq = []
    for tok in tokens:
        tl = tok.lower()
        if tl in STOPWORDS:
            if len(cur_seq) > len(best_seq):
                best_seq = cur_seq
            cur_seq = []
        else:
            cur_seq.append(tok)
    if len(cur_seq) > len(best_seq):
        best_seq = cur_seq

    # Limit to at most 4 words for term
    if best_seq:
        term = " ".join(best_seq[:4])
        return term

    # As final fallback, return the last up to 3 tokens (likely noun phrase)
    last_piece = " ".join(tokens[-3:])
    return last_piece

# NEW: fetch_term_info helper
def fetch_term_info(term: str) -> dict:
    """
    Convenience helper: try Wikipedia summary -> rewrite with OpenAI if available,
    otherwise fallback to OpenAI generation.
    Returns dict: {name, description, logo, source}
    """
    term = (term or "").strip()
    if not term:
        return {"name": "", "description": "", "logo": PLACEHOLDER_LOGO, "source": "none"}

    summary, thumb = fetch_wikipedia_summary(term)
    if summary:
        description = rewrite_to_50_words_with_ai(summary, term=term)
        logo_url = thumb if thumb else PLACEHOLDER_LOGO
        return {"name": term, "description": description, "logo": logo_url, "source": "Wikipedia"}

    # fallback AI
    description = generate_50_word_description_with_ai(term)
    source = "OpenAI" if OPENAI_KEY else "Fallback"
    return {"name": term, "description": description, "logo": PLACEHOLDER_LOGO, "source": source}
