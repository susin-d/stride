"""Values for inline scripts in the few HTML pages the API serves itself."""

import json
from typing import Any

# json.dumps leaves these as they are, and "</script>" inside a string would end the script.
_UNSAFE = {ord(char): f"\\u{ord(char):04x}" for char in "<>&\u2028\u2029"}


def script_json(value: Any) -> str:
    """A JavaScript literal that is safe inside a ``<script>`` element."""
    return json.dumps(value).translate(_UNSAFE)
