from main import SearchRequest,SOURCES,clean
def test_default_sources(): assert SearchRequest(keywords="genomics").sources==["scholarshipdb","findaphd"]
def test_source_allowlist(): assert set(SOURCES)=={"scholarshipdb","findaphd"}
def test_whitespace_cleanup(): assert clean("PhD   in genomics")=="PhD in genomics"
def test_page_limit_validation():
 try: SearchRequest(keywords="genomics",pages=20)
 except Exception: return
 assert False,"pages over 5 must be rejected"