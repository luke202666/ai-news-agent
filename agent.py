import os
import requests
import feedparser
import smtplib
from email.mime.text import MIMEText
from typing import List, Dict
from openai import OpenAI

# =========================
# ENV VARIABLES
# =========================
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER")

# =========================
# OPENAI CLIENT
# =========================
client = OpenAI(api_key=OPENAI_API_KEY)

# =========================
# FETCH NEWS
# =========================
def fetch_news() -> List[Dict]:
    articles = []

    # --- NewsAPI
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": "technology OR tech OR AI OR economy OR Nasdaq",
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 30,
        "apiKey": NEWSAPI_KEY,
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        for art in data.get("articles", []):
            articles.append({
                "title": art.get("title"),
                "summary": art.get("description"),
                "url": art.get("url")
            })
    except Exception as e:
        print(f"[ERROR] NewsAPI failed: {e}")

    # --- RSS feeds
    feeds = [
        "https://www.cnbc.com/id/10000664/device/rss/rss.html",
        "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
        "https://techcrunch.com/feed/"
    ]

    for feed_url in feeds:
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries[:10]:
                articles.append({
                    "title": entry.title,
                    "summary": entry.get("summary", ""),
                    "url": entry.link
                })
        except Exception as e:
            print(f"[ERROR] RSS failed ({feed_url}): {e}")

    return articles


# =========================
# SUMMARIZE WITH GPT
# =========================
def summarize_news(articles: List[Dict], topic: str | None = None) -> str:
    if not articles:
        return "No news available today."

    articles_text = "\n".join(
        [f"- {a['title']} ({a['url']})" for a in articles]
    )

    prompt = f"""
You are a senior financial and technology analyst.

TASK:
- Select the 10 most important news items
- Focus on technology, economy, Nasdaq-related companies
- Remove duplicates
- Write a concise executive briefing

OPTIONAL FOCUS SECTOR: {topic}

FORMAT:
1. Executive Summary (max 6 lines)
2. Top 10 Essential News (1–2 lines each)
3. Nasdaq / Market Signals (if relevant)

ARTICLES:
{articles_text}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3
    )

    return response.choices[0].message.content.strip()


# =========================
# EMAIL
# =========================
def send_email(text: str):
    msg = MIMEText(text, "plain", "utf-8")
    msg["Subject"] = "Daily AI Tech & Market Briefing"
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)
    except Exception as e:
        print(f"[ERROR] Email failed: {e}")


# =========================
# TELEGRAM
# =========================
def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text[:4000]  # Telegram limit safety
    }

    try:
        requests.post(url, data=payload, timeout=10)
    except Exception as e:
        print(f"[ERROR] Telegram failed: {e}")


# =========================
# MAIN
# =========================
def run_agent(topic: str | None = None):
    print("🔎 Fetching news...")
    articles = fetch_news()

    print("🧠 Summarizing...")
    briefing = summarize_news(articles, topic)

    print("📧 Sending email...")
    send_email(briefing)

    print("📨 Sending Telegram...")
    send_telegram(briefing)

    print("✅ Done.")


if __name__ == "__main__":
    run_agent()
