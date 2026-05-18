from services.adapt.gateway.chaoxing_scraper import _extract_hidden_input, _image_bytes_to_data_url


def test_extract_hidden_input_supports_value_before_id():
    html = '''
    <body>
      <input type="hidden" value="64125de6570f48968b2c0da0e73bebf5" id="uuid"/>
      <input type="hidden" value="18641a1c6c3b906e1a4c445b74ceeacf" id="enc"/>
    </body>
    '''

    assert _extract_hidden_input(html, "uuid") == "64125de6570f48968b2c0da0e73bebf5"
    assert _extract_hidden_input(html, "enc") == "18641a1c6c3b906e1a4c445b74ceeacf"


def test_image_bytes_to_data_url_prefers_detected_png_signature_over_wrong_header():
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"

    result = _image_bytes_to_data_url(png_bytes, "image/jpeg")

    assert result.startswith("data:image/png;base64,")
