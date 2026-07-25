"""
cms_link_utils.py
===================

توابع خالص کمکی ماژول Link Assistant (فاز ۴).

⚠️ عمداً یک Tokenizer/Stopword-list مستقل از cms_seo_analyzer.py (فاز ۳)
دارد — با این‌که کمی همپوشانی کد پیش می‌آید، طبق قانون «هر ماژول کاملاً
مستقل» ترجیح داده شد این ماژول به هیچ فایلی از ماژول‌های دیگر وابسته نباشد
تا تغییر آینده‌ی یک ماژول باعث شکستن ماژول دیگر نشود.
"""

import re
from typing import Dict, List, Set

STOPWORDS = {
    "و", "در", "به", "از", "که", "این", "را", "با", "است", "برای", "آن", "یک", "تا",
    "هم", "نیز", "اما", "یا", "شد", "شود", "بود", "دارد", "دارند", "کرد", "کند",
    "خود", "های", "هایی", "می", "شده", "اند", "بر", "روی", "چون", "اگر", "چه",
}

TAG_RE = re.compile(r"<[^>]+>")
WORD_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
INTERNAL_HREF_RE = re.compile(r"""<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>""", re.IGNORECASE)


def extract_keywords_set(html: str, top_n: int = 15, min_length: int = 3) -> Set[str]:
    text = TAG_RE.sub(" ", html or "")
    words = [w.lower() for w in WORD_RE.findall(text) if len(w) >= min_length and w.lower() not in STOPWORDS]
    freq: Dict[str, int] = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: kv[1], reverse=True)
    return {w for w, _ in ranked[:top_n]}


def jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return round(intersection / union, 3) if union else 0.0


def extract_internal_hrefs(html: str, site_domain: str = "") -> List[str]:
    """فقط لینک‌های داخلی (نسبی یا هم‌دامنه با سایت) را برمی‌گرداند، به‌شکل نرمال‌شده (فقط path)."""
    site_domain = (site_domain or "").replace("https://", "").replace("http://", "").rstrip("/")
    hrefs = []
    for href in INTERNAL_HREF_RE.findall(html or ""):
        if href.startswith("#") or href.startswith("mailto:") or href.startswith("tel:"):
            continue
        if href.startswith("/"):
            hrefs.append(href.split("?")[0].split("#")[0])
        elif site_domain and site_domain in href:
            # http(s)://domain/path -> /path
            path = href.split(site_domain, 1)[-1]
            if not path.startswith("/"):
                path = "/" + path
            hrefs.append(path.split("?")[0].split("#")[0])
    return hrefs


def slug_from_blog_path(path: str) -> str:
    """از '/blog/my-slug' مقدار 'my-slug' را استخراج می‌کند؛ در غیر این صورت رشته‌ی خالی."""
    match = re.match(r"^/blog/([^/]+)/?$", path or "")
    return match.group(1) if match else ""
