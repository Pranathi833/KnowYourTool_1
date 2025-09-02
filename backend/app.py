# backend/app.py
from flask import Flask, request, jsonify, render_template
from rapidfuzz import process, fuzz
import os
from db_helper import init_db, get_tool, save_tool, add_history, get_recent, get_history
from fetch_helper import fetch_wikipedia_summary, rewrite_to_50_words_with_ai, generate_50_word_description_with_ai, PLACEHOLDER_LOGO

# Location for templates: backend/templates/index.html (we'll put frontend index.html there)
app = Flask(__name__, template_folder="templates", static_folder="static")

# load keywords list from tools table initially + tools_data OR create a keyword list
# For better detection we create a simple in-memory list from tools_data + DB keys
from tools_data import INITIAL_TOOLS
KEYWORDS = list(INITIAL_TOOLS.keys())

# Initialize DB on server start
init_db()

# If database has keys (tools table), add them to KEYWORDS
# read tools table names
import sqlite3
from db_helper import DB_FILE
def load_db_keywords():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name FROM tools")
    rows = c.fetchall()
    conn.close()
    for r in rows:
        if r[0] not in KEYWORDS:
            KEYWORDS.append(r[0])

load_db_keywords()

@app.route("/")
def index():
    return render_template("index.html")  # serves frontend/index.html (moved into templates)

@app.route("/api/query", methods=["POST"])
def query():
    payload = request.get_json()
    if not payload or "text" not in payload:
        return jsonify({"error": "missing text"}), 400

    text = payload["text"].strip()
    if not text:
        return jsonify({"error": "empty text"}), 400

    # Find keyword matches using rapidfuzz (compare the full recognized text to keywords)
    matches = process.extract(text, KEYWORDS, scorer=fuzz.token_sort_ratio, limit=5)
    # matches is list of tuples (keyword, score, idx)
    selected = []
    for match in matches:
        name, score, _ = match
        if score >= 65:
            selected.append({"name": name, "score": int(score)})
    if not selected:
        # No close match -> return not found
        return jsonify({"results": [], "message": "No technical term detected."})

    results = []
    for item in selected:
        name = item["name"]
        # Look up in DB
        tool = get_tool(name)
        if tool:
            desc = tool["description"]
            logo = tool["logo"] or PLACEHOLDER_LOGO
            source = tool["source"] or "db"
            # ensure 50-word description (prefer AI rewrite if available)
            short_desc = rewrite_to_50_words_with_ai(desc, term=name)
            # save an entry in history
            add_history(name, short_desc, logo, source)
            results.append({"name": name, "description": short_desc, "logo": logo, "source": source})
            continue

        # Not in DB -> try Wikipedia
        wiki_summary, thumb = fetch_wikipedia_summary(name)
        if wiki_summary:
            # rewrite to 50 words if OPENAI key exists, else truncate
            short_desc = rewrite_to_50_words_with_ai(wiki_summary, term=name)
            logo_url = thumb if thumb else PLACEHOLDER_LOGO
            save_tool(name, short_desc, logo_url, source="wiki")
            add_history(name, short_desc, logo_url, "wiki")
            results.append({"name": name, "description": short_desc, "logo": logo_url, "source": "wiki"})
            continue

        # fallback to AI generate (50 words)
        ai_desc = generate_50_word_description_with_ai(name)
        logo_url = PLACEHOLDER_LOGO
        save_tool(name, ai_desc, logo_url, source="ai")
        add_history(name, ai_desc, logo_url, "ai")
        results.append({"name": name, "description": ai_desc, "logo": logo_url, "source": "ai"})

    return jsonify({"results": results})

@app.route("/api/recent", methods=["GET"])
def recent():
    recs = get_recent(6)
    return jsonify({"recent": recs})

@app.route("/api/history", methods=["GET"])
def history():
    recs = get_history()
    return jsonify({"history": recs})

@app.route("/api/clear_history", methods=["POST"])
def clear_history():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM history")
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

if __name__ == "__main__":
    # Make sure templates folder and index.html exist inside backend/templates
    app.run(debug=True, host="0.0.0.0", port=5000)
