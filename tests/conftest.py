from __future__ import annotations

import pytest


@pytest.fixture
def sample_html() -> str:
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Trang mẫu</title>
        <meta name="description" content="Mô tả trang mẫu">
        <link rel="stylesheet" href="/css/style.css">
        <script src="/js/app.js"></script>
    </head>
    <body>
        <nav><a href="/">Trang chủ</a></nav>
        <h1>Tiêu đề chính</h1>
        <p>Nội dung trang mẫu để test.</p>
        <a href="/page1">Trang 1</a>
        <a href="/page2">Trang 2</a>
        <a href="https://external.com/other">External</a>
        <a href="mailto:test@example.com">Email</a>
        <a href="javascript:void(0)">JS Link</a>
        <img src="/images/logo.png" alt="Logo">
        <table>
            <thead>
                <tr><th>Tên</th><th>Giá</th></tr>
            </thead>
            <tbody>
                <tr><td>Sản phẩm A</td><td>100</td></tr>
                <tr><td>Sản phẩm B</td><td>200</td></tr>
            </tbody>
        </table>
    </body>
    </html>
    """
