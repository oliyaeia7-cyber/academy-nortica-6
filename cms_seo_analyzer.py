"""
cms_seo_analyzer.py
====================

توابع خالص تحلیل محتوا برای ماژول SEO Assistant (فاز ۳). عمداً هیچ
وابستگی‌ای به دیتابیس یا FastAPI ندارد تا کاملاً قابل تست واحد (Unit Test)
و قابل استفاده‌ی مجدد باشد.
"""

import re
from collections import Counter
from typing import Dict, List, Tuple
from urllib.parse import urlparse

# فهرست کوتاه کلمات ربط/حرف‌اضافه‌ی پرتکرار فارسی که در تحلیل کلمات کلیدی نادیده گرفته می‌شوند
PERSIAN_STOPWORDS = {
    "و", "در", "به", "از", "که", "این", "را", "با", "است", "برای", "آن", "یک", "تا",
    "هم", "نیز", "اما", "یا", "شد", "شود", "بود", "دارد", "دارند", "کرد", "کند",
    "خود", "های", "هایی", "می", "شده", "اند", "بر", "روی", "چون", "اگر", "چه",
    "را", "همه", "هر", "چند", "پس", "بی", "بین", "زیر", "بالا", "کجا", "چرا",
}

HEADING_RE = re.compile(r"<h([2-4])[^>]*>(.*?)</h\1>", re.IGNORECASE | re.DOTALL)
IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
IMG_ALT_RE = re.compile(r"""alt\s*=\s*["']([^"']*)["']""", re.IGNORECASE)
LINK_RE = re.compile(r"""<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>""", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
WORD_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
SENTENCE_SPLIT_RE = re.compile(r"[.!؟?\n]+")


def strip_tags(html: str) -> str:
    return TAG_RE.sub(" ", html or "")


def tokenize_words(text: str) -> List[str]:
    return WORD_RE.findall(text or "")


def count_words(html: str) -> int:
    return len(tokenize_words(strip_tags(html)))


def extract_headings(html: str) -> List[Tuple[int, str]]:
    result = []
    for level, inner in HEADING_RE.findall(html or ""):
        result.append((int(level), strip_tags(inner).strip()))
    return result


def extract_images(html: str) -> List[Dict[str, str]]:
    images = []
    for tag in IMG_RE.findall(html or ""):
        alt_match = IMG_ALT_RE.search(tag)
        images.append({"tag": tag, "alt": alt_match.group(1) if alt_match else ""})
    return images


def extract_links(html: str, site_domain: str = "") -> Dict[str, List[str]]:
    internal, external = [], []
    site_domain = (site_domain or "").replace("https://", "").replace("http://", "").rstrip("/")
    for href in LINK_RE.findall(html or ""):
        if href.startswith("#") or href.startswith("mailto:") or href.startswith("tel:"):
            continue
        if href.startswith("/") or (site_domain and site_domain in href):
            internal.append(href)
        else:
            parsed = urlparse(href)
            if parsed.scheme in ("http", "https"):
                external.append(href)
            else:
                internal.append(href)
    return {"internal": internal, "external": external}


def keyword_density(html: str, keyword: str) -> float:
    if not keyword or not keyword.strip():
        return 0.0
    words = tokenize_words(strip_tags(html).lower())
    total = len(words)
    if total == 0:
        return 0.0
    keyword_words = tokenize_words(keyword.lower())
    if not keyword_words:
        return 0.0
    n = len(keyword_words)
    occurrences = 0
    for i in range(total - n + 1):
        if words[i:i + n] == keyword_words:
            occurrences += 1
    return round((occurrences * n / total) * 100, 2)


def top_keywords(html: str, top_n: int = 10, min_length: int = 2) -> List[Tuple[str, int]]:
    """
    استخراج آماری کلمات پرتکرار (heuristic) به‌عنوان جایگزین ساده برای
    Keyword Suggestion / Related Keywords / LSI Keywords. این یک تحلیل
    آماری است، نه یک پیشنهاد مبتنی بر درک معنایی هوش مصنوعی.
    """
    words = [
        w.lower() for w in tokenize_words(strip_tags(html))
        if len(w) >= min_length and w.lower() not in PERSIAN_STOPWORDS and not w.isdigit()
    ]
    counter = Counter(words)
    return counter.most_common(top_n)


def readability_score(html: str) -> Dict:
    """
    شاخص خوانایی سفارشی و تقریبی (نه یک استاندارد جهانی مثل Flesch، چون
    آن فرمول‌ها برای زبان فارسی طراحی نشده‌اند). بر اساس میانگین طول جمله
    (تعداد کلمه) و میانگین طول کلمه محاسبه می‌شود.
    """
    text = strip_tags(html)
    sentences = [s for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
    words = tokenize_words(text)

    if not words or not sentences:
        return {"score": 0, "label": "قابل ارزیابی نیست (محتوا خالی است)"}

    avg_sentence_len = len(words) / len(sentences)
    avg_word_len = sum(len(w) for w in words) / len(words)

    # فرمول تقریبی: جملات کوتاه‌تر و کلمات کوتاه‌تر = خوانایی بالاتر
    score = 100 - (avg_sentence_len * 1.5) - (avg_word_len * 4)
    score = max(0, min(100, round(score)))

    if score >= 70:
        label = "خیلی روان"
    elif score >= 50:
        label = "متوسط"
    elif score >= 30:
        label = "نسبتاً سنگین"
    else:
        label = "سنگین"

    return {
        "score": score,
        "label": label,
        "avg_sentence_length_words": round(avg_sentence_len, 1),
        "avg_word_length_chars": round(avg_word_len, 1),
    }
