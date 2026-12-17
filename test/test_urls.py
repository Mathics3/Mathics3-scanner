import os
from test.helper import yaml_data
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import pytest


# This test is slow, so do only on request!
@pytest.mark.skipif(
    not os.environ.get("MATHICS3_LINT"), reason="Lint checking done only when specified"
)
def test_yaml_urls():
    for k, v in yaml_data.items():
        # This code can be used to start some point down the list
        if k < "Up":
            continue
        # for field in ("unicode-reference", "wl-reference"):
        for field in ("unicode-reference",):
            url = v.get(field)
            if url:
                try:
                    with urlopen(url) as response:
                        html = response.read()
                        assert (
                            html
                        ), f"should have been able to get HTML for {k} ({url})"
                        print(f"got {k}")
                except (URLError, HTTPError):
                    assert False, f"{k} ({url}) fails"
