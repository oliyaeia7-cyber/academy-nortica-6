"""
test_cms_seo_analyzer.py
==========================

تست‌های واحد توابع خالص تحلیل‌گر سئو (بدون نیاز به FastAPI/DB/شبکه).
این فایل با پایتون خالص (بدون هیچ وابستگی خارجی) قابل اجراست:

    python3 test_cms_seo_analyzer.py
"""

from cms_seo_analyzer import (
    strip_tags, count_words, extract_headings, extract_images, extract_links,
    keyword_density, top_keywords, readability_score,
)

SAMPLE_HTML = """
<p>این یک مقاله‌ی آزمایشی درباره‌ی برنامه‌ریزی کنکور است.</p>
<h2>بخش اول</h2>
<p>برنامه‌ریزی کنکور نیاز به نظم دارد. برنامه‌ریزی کنکور بدون نظم بی‌فایده است.</p>
<img src="a.jpg" alt="تصویر برنامه‌ریزی">
<img src="b.jpg">
<a href="/blog/other-article">مقاله مرتبط</a>
<a href="https://example.com">منبع خارجی</a>
"""


def test_strip_tags():
    assert "<" not in strip_tags(SAMPLE_HTML)


def test_count_words():
    assert count_words(SAMPLE_HTML) > 10


def test_extract_headings():
    headings = extract_headings(SAMPLE_HTML)
    assert headings == [(2, "بخش اول")]


def test_extract_images_missing_alt():
    images = extract_images(SAMPLE_HTML)
    assert len(images) == 2
    missing = [i for i in images if not i["alt"]]
    assert len(missing) == 1


def test_extract_links():
    links = extract_links(SAMPLE_HTML, site_domain="noortika.onrender.com")
    assert len(links["internal"]) == 1
    assert len(links["external"]) == 1


def test_keyword_density():
    density = keyword_density(SAMPLE_HTML, "برنامه‌ریزی کنکور")
    assert density > 0


def test_keyword_density_missing_keyword():
    assert keyword_density(SAMPLE_HTML, "کلمه نامرتبط xyz") == 0.0


def test_top_keywords_excludes_stopwords():
    keywords = dict(top_keywords(SAMPLE_HTML))
    assert "و" not in keywords
    assert "است" not in keywords


def test_readability_score_on_empty():
    result = readability_score("")
    assert result["score"] == 0


def test_readability_score_on_content():
    result = readability_score(SAMPLE_HTML)
    assert 0 <= result["score"] <= 100
    assert result["label"]


if __name__ == "__main__":
    import sys
    tests = [obj for name, obj in list(globals().items()) if name.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"OK   {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
