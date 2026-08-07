"""Basic tests for msgparse functionality."""

import pytest
from src.msgparse import Message, extract_links


class TestExtractLinks:
    """Test URL extraction functionality."""

    def test_extract_single_link(self):
        """Test extracting a single URL."""
        text = "Visit https://example.com for more info"
        links = extract_links(text)
        assert links == ["https://example.com"]

    def test_extract_multiple_links(self):
        """Test extracting multiple URLs."""
        text = "Visit https://example.com and http://test.org"
        links = extract_links(text)
        assert "https://example.com" in links
        assert "http://test.org" in links

    def test_extract_no_links(self):
        """Test text with no URLs."""
        text = "This is just plain text"
        links = extract_links(text)
        assert links == []

    def test_extract_empty_text(self):
        """Test empty text input."""
        links = extract_links("")
        assert links == []

    def test_extract_none_text(self):
        """Test None text input."""
        links = extract_links(None)
        assert links == []


class TestMessage:
    """Test Message class functionality."""

    def test_from_file_nonexistent(self):
        """Test for file that is nonexistent"""
        with pytest.raises(FileNotFoundError, match="File not found"):
            Message.from_file("nonexistent.msg")

    def test_from_file_unsupported_format(self, tmp_path):
        """Test for file that is not supported"""
        # Create a dummy txt file so it exists
        badfile = tmp_path / "test.txt"
        badfile.write_text("dummy content")
        with pytest.raises(ValueError, match="Unsupported file format"):
            Message.from_file(badfile)


if __name__ == "__main__":
    pytest.main([__file__])
