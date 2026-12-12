"""Check schema declarations without a lab device."""

import pytest

from tests.integration.replies import yang_module_name


@pytest.mark.parametrize(
    "content, expected",
    [
        ("module foo-bar {", "foo-bar"),
        (" // module ignored {\n/* comment */ submodule 'foo.bar' {", "foo.bar"),
        ("/**/" * 1000 + 'module "foo" {', "foo"),
        ("/* module hidden {", None),
        ("// module hidden {", None),
        ("/* done */ invalid /* comment */ module hidden {", None),
        ("module 'unclosed {", None),
    ],
)
def test_yang_module_name(content, expected):
    assert yang_module_name(content) == expected
