import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from email.utils import parsedate_to_datetime

import pandas as pd
import streamlit as st


def read_feed(text):
    """Date, headline, source and link for each story in a news feed."""
    rows = []
    for item in ElementTree.fromstring(text).iter("item"):
        link, date = item.findtext("link", ""), item.findtext("pubDate")
        if link.startswith("https://") and date:
            source = item.findtext("source", "")
            rows.append({"Date": parsedate_to_datetime(date).date(), "Source": source, "Link": link,
                         "Headline": item.findtext("title", "").removesuffix(f" - {source}")})
    table = pd.DataFrame(rows, columns=["Date", "Headline", "Source", "Link"])
    return table.sort_values("Date", ascending=False).drop_duplicates("Headline")


@st.cache_data(ttl=3600, show_spinner="Looking for news")
def get_news(query, days=180, count=10):
    address = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{query} when:{days}d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    request = urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=15) as reply:
        return read_feed(reply.read()).head(count)
