"""
test_cms_link_utils.py
=========================

تست‌های واحد توابع خالص Link Assistant (بدون هیچ وابستگی خارجی):

    python3 test_cms_link_utils.py
"""

from cms_link_utils import (
    extract_keywords_set, jaccard_similarity, extract_internal_hrefs, slug_from_blog_path,
)

SAMPLE_HTML = """
<p>برنامه‌ریزی کنکور یکی از مهم‌ترین بخش‌های موفقیت داوطلبان کنکور است.</p>
<a href="/blog/motivation-tips">مقاله انگیزشی</a>
<a href="https://noortika.onrender.com/blog/study-schedule">برنامه مطالعاتی</a>
<a href="https://example.com/other">لینک خارجی</a>
<a href="#section2">لینک داخل صفحه</a>
"""


def test_extract_keywords_set_excludes_stopwords():
    kw = extract_keywords_set(SAMPLE_HTML)
    assert "است" not in kw
    assert "کنکور" in kw or "برنامه" in kw or "ریزی" in kw


def test_jaccard_similarity_identical_sets():
    s = {"a", "b", "c"}
    assert jaccard_similarity(s, s) == 1.0


def test_jaccard_similarity_disjoint_sets():
    assert jaccard_similarity({"a"}, {"b"}) == 0.0


def test_jaccard_similarity_empty_set():
    assert jaccard_similarity(set(), {"a"}) == 0.0


def test_extract_internal_hrefs_relative_and_same_domain():
    hrefs = extract_internal_hrefs(SAMPLE_HTML, site_domain="noortika.onrender.com")
    assert "/blog/motivation-tips" in hrefs
    assert "/blog/study-schedule" in hrefs
    assert not any("example.com" in h for h in hrefs)
    assert not any(h.startswith("#") for h in hrefs)


def test_slug_from_blog_path():
    assert slug_from_blog_path("/blog/my-article") == "my-article"
    assert slug_from_blog_path("/blog/my-article/") == "my-article"
    assert slug_from_blog_path("/plan") == ""
    assert slug_from_blog_path("") == ""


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
