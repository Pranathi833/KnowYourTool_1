# backend/app.py
from flask import Flask, request, jsonify, render_template
import os
from db_helper import init_db, add_history, get_recent, get_history, clear_history
# import helpers from fetch_helper (keeps existing functions + new helpers)
from fetch_helper import (
    fetch_wikipedia_summary,
    rewrite_to_50_words_with_ai,
    generate_50_word_description_with_ai,
    PLACEHOLDER_LOGO,
    extract_technical_term,
    fetch_term_info,
)

app = Flask(__name__, template_folder="templates", static_folder="static")

# Initialize DB (history only)
init_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/query", methods=["POST"])
def query():
    """
    Accepts JSON: { "text": "<transcript from mic or typed>" }
    Behavior:
      - Extract a single technical term from the transcript (using extract_technical_term).
      - Fetch info for that term (Wikipedia -> rewrite or OpenAI fallback) via fetch_term_info().
      - Save a single history entry for the extracted term.
      - Return {"results": [ {name, description, logo, source} ] }
    """
    payload = request.get_json()
    if not payload or "text" not in payload:
        return jsonify({"error": "missing text"}), 400

    raw_text = payload["text"].strip()
    if not raw_text:
        return jsonify({"error": "empty text"}), 400

    # Extract just the technical term (this will use OpenAI if available, otherwise fallback heuristic)
    try:
        term = extract_technical_term(raw_text)
    except Exception as e:
        # If extraction fails for any reason, fall back to using the raw_text
        app.logger.exception("Term extraction failed, falling back to raw text: %s", e)
        term = raw_text

    if not term:
        return jsonify({"results": [], "message": "No technical term detected."})

    # Fetch term info (wikipedia -> rewrite -> ai fallback). This returns a dict:
    # { "name", "description", "logo", "source" }
    info = fetch_term_info(term)

    # Normalize keys and ensure we have values
    name = info.get("name", term)
    description = info.get("description", "") or ""
    logo_url = info.get("logo") or PLACEHOLDER_LOGO
    source = info.get("source", "") or "unknown"

    # Save to history (DB)
    try:
        add_history(name, description, logo_url, source)
    except Exception as e:
        app.logger.exception("Failed to add history entry: %s", e)

    results = [{"name": name, "description": description, "logo": logo_url, "source": source}]
    return jsonify({"results": results})


@app.route("/api/recent", methods=["GET"])
def recent():
    recs = get_recent(5)
    return jsonify({"recent": recs})


@app.route("/api/history", methods=["GET"])
def history():
    recs = get_history()
    return jsonify({"history": recs})


@app.route("/api/clear_history", methods=["POST"])
def clear_hist():
    clear_history()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
