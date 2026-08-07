"""URL extraction from message bodies.

Kept deliberately free of I/O and of any rendering concern: the web frontend
defangs these URLs before display, and the CLI prints them raw. Neither policy
belongs here.
"""

import re

# Case-insensitive regex to catch both HTTP and HTTPS
_URL_PATTERN = r"(?i)(https?://[^\s]+)"

# Trailing characters that are almost always sentence punctuation rather than
# part of the URL itself.
_TRAILING_PUNCTUATION = r'[.,):;"!?\s]+$'


def extract_links(text: str) -> list[str]:
    """Extract http/https urls from text.

    Args:
        text: The text to search for URLs

    Returns:
        List of URLs found in the text

    Raises:
        TypeError: If text is bytes rather than str
    """
    if not text:
        return []

    matches = re.findall(_URL_PATTERN, text)

    # Clean up URLs by removing trailing punctuation
    cleaned_matches = []
    for match in matches:
        cleaned = re.sub(_TRAILING_PUNCTUATION, "", match)
        cleaned_matches.append(cleaned)

    return cleaned_matches
