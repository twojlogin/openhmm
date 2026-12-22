from core import web_security


def test_is_local_host_header():
    assert web_security.is_local_host_header("localhost")
    assert web_security.is_local_host_header("127.0.0.1:8080")
    assert web_security.is_local_host_header("[::1]:5000")
    assert not web_security.is_local_host_header("evil.example")
    assert not web_security.is_local_host_header("")


def test_same_origin_request_blocks_cross_site():
    assert not web_security.same_origin_request({"Origin": "https://evil.example"}, "localhost:5000")
    assert not web_security.same_origin_request({"Sec-Fetch-Site": "cross-site"}, "localhost:5000")


def test_same_origin_request_allows_same_origin_and_cli():
    assert web_security.same_origin_request({"Origin": "http://localhost:5000"}, "localhost:5000")
    assert web_security.same_origin_request({"Sec-Fetch-Site": "same-origin"}, "localhost:5000")
    assert web_security.same_origin_request({}, "localhost:5000")


def test_token_ok():
    assert web_security.token_ok(None, "") is True
    assert web_security.token_ok("secret", "secret") is True
    assert web_security.token_ok("wrong", "secret") is False
