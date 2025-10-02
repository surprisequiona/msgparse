"""Comprehensive tests for msgparse functionality."""
import pytest
import os
import tempfile
from unittest.mock import Mock, patch, mock_open
from src.msgparse import Message, extract_links


class TestExtractLinksComprehensive:
    """Comprehensive URL extraction tests."""
    
    def test_extract_multiple_url_patterns(self):
        """Test extracting various URL patterns."""
        text = """
        Visit https://www.example.com/page?id=123
        Also check http://subdomain.example.org/path#fragment
        Email me at mailto:contact@example.com
        File location: ftp://files.example.net/download.zip
        IPv4: http://192.168.1.1:8080/admin
        IPv6: http://[2001:db8::1]:80/
        """
        links = extract_links(text)
        expected_urls = [
            "https://www.example.com/page?id=123",
            "http://subdomain.example.org/path#fragment",
            "http://192.168.1.1:8080/admin",
            "http://[2001:db8::1]:80/"
        ]
        assert all(url in links for url in expected_urls)
        # mailto and ftp should not be included (only http/https)
        assert "mailto:contact@example.com" not in links
        assert "ftp://files.example.net/download.zip" not in links
    
    def test_extract_urls_with_text_around(self):
        """Test URLs embedded in natural text."""
        text = "Check out this link: https://github.com/user/repo for more info, and also http://docs.example.com."
        links = extract_links(text)
        assert "https://github.com/user/repo" in links
        assert "http://docs.example.com" in links  # Should be cleaned of trailing period
    
    def test_extract_urls_in_parentheses(self):
        """Test URLs inside parentheses with punctuation."""
        text = "See (https://example.com/page?q=test&x=1) for details."
        links = extract_links(text)
        assert "https://example.com/page?q=test&x=1" in links  # Should be cleaned of trailing )   
    
    def test_extract_no_urls_different_protocols(self):
        """Test that non-http protocols are ignored."""
        text = "Contact via email: contact@example.com or ftp://server.com/file"
        links = extract_links(text)
        assert len(links) == 0
    
    def test_extract_urls_case_sensitivity(self):
        """Test URL extraction preserves case."""
        text = "Check HTTP://EXAMPLE.COM and https://Test.COM/case"
        links = extract_links(text)
        assert "HTTP://EXAMPLE.COM" in links
        assert "https://Test.COM/case" in links


class TestMessageEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_print_basic_info_with_none_values(self):
        """Test printing when some fields are None."""
        msg = Message(
            date=None,
            sender=None,
            recipients=None,
            subject=None,
            body=None
        )
        # Should not raise exception
        msg.print_basic_info()
        # Test would need to capture output to verify formatting
    
    def test_print_links_empty_list(self):
        """Test printing when links list is empty."""
        msg = Message(links=[])
        msg.print_links()
        # Should not raise exception
    
    def test_print_attachments_none_values(self):
        """Test printing when attachments contains None values."""
        msg = Message(attachments=["file1.pdf", None, "file2.txt"])
        msg.print_attachments()
        # Should not raise exception
    
    def test_extract_links_from_none_body(self):
        """Test link extraction when body is None."""
        msg = Message(body=None, links=None)
        msg.links = extract_links(msg.body)
        assert msg.links == []


class TestRealEmailFile:
    """Test with actual EML file."""
    
    def test_parse_real_eml_file(self):
        """Test parsing a real EML file."""
        eml_file = os.path.join(os.path.dirname(__file__), "sample_email.eml")
        
        # Check if file exists (it should)
        assert os.path.exists(eml_file)
        
        # Parse the email
        msg = Message.from_eml(eml_file)
        
        # Verify extracted data
        assert "John Doe" in msg.sender
        assert "john@example.com" in msg.sender
        assert msg.subject == "Test Email with Attachments and Links"
        assert "2025-01-15T10:30:00+00:00" in msg.date
        
        # Verify recipients
        assert msg.recipients is not None
        assert len(msg.recipients) > 0
        assert any("jane@example.com" in recipient for recipient in msg.recipients)
        
        # Verify body content
        assert msg.body is not None
        assert "test email" in msg.body.lower()
        
        # Verify links extraction
        assert msg.links is not None
        assert len(msg.links) >= 2
        assert any("https://www.example.com" in link for link in msg.links)
        
        # Verify attachments
        assert msg.attachments is not None
        assert len(msg.attachments) == 2
        assert "document.pdf" in msg.attachments
        assert "data.csv" in msg.attachments
        
        # Verify headers
        assert msg.header is not None
        assert "Message-Id" in msg.header
        assert "MIME-Version" in msg.header
    
    def test_parse_nonexistent_file(self):
        """Test parsing nonexistent file."""
        with pytest.raises(FileNotFoundError, match="EML file not found"):
            Message.from_eml("nonexistent.eml")
    
    def test_parse_unsupported_format(self):
        """Test parsing unsupported file format."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"dummy content")
            temp_file = f.name
        
        try:
            with pytest.raises(ValueError, match="Unsupported file format"):
                Message.from_file(temp_file)
        finally:
            os.unlink(temp_file)


class TestMessageIntegration:
    """Integration tests for Message class."""
    
    @patch('src.msgparse.extract_msg')
    def test_msg_parsing_exception_handling(self, mock_extract_msg):
        """Test MSG parsing handles exceptions properly."""
        # Simulate extract_msg error
        mock_extract_msg.Message.side_effect = Exception("MSG parsing failed")
        
        with pytest.raises(ValueError, match="Failed to parse MSG file"):
            Message.from_msg("test.msg")
    
    def test_message_print_all_integration(self):
        """Test that print_all works end-to-end."""
        msg = Message(
            date="2025-01-15T10:30:00+00:00",
            sender="test@example.com",
            recipients=["recipient@example.com"],
            subject="Test Subject",
            body="Test body with link https://example.com",
            attachments=["test.pdf"],
            links=["https://example.com"]
        )
        
        # Should not raise exceptions
        msg.print_all()
    
    def test_file_detection_case_insensitive(self):
        """Test file extension detection is case insensitive."""
        # Create temporary EML files with different cases
        with tempfile.NamedTemporaryFile(suffix=".EML", delete=False, mode='w') as f:
            f.write("""From: test@example.com
To: recipient@example.com
Subject: Test

Test body
""")
            eml_file_upper = f.name

        with tempfile.NamedTemporaryFile(suffix=".EmL", delete=False, mode='w') as f:
            f.write("""From: test@example.com
To: recipient@example.com
Subject: Test Mixed Case

Test body content
""")
            eml_file_mixed = f.name

        try:
            # These should work (case insensitive)
            msg1 = Message.from_file(eml_file_upper)
            msg2 = Message.from_file(eml_file_mixed)
            
            assert msg1 is not None
            assert msg2 is not None
            
        finally:
            os.unlink(eml_file_upper)
            os.unlink(eml_file_mixed)


class TestComprehensiveErrorHandling:
    """Test comprehensive error handling."""
    
    def test_eml_parsing_invalid_format(self):
        """Test EML parsing with malformed email."""
        with tempfile.NamedTemporaryFile(suffix=".eml", delete=False, mode='w') as f:
            # Write malformed email content
            f.write("This is not a valid email\nJust some random text\n")
            invalid_file = f.name
        
        try:
            # Should still parse but might have limited data
            msg = Message.from_eml(invalid_file)
            assert msg is not None  # Should not crash
            
        finally:
            os.unlink(invalid_file)
    
    def test_extract_links_with_bytes_input(self):
        """Test link extraction with bytes instead of string."""
        # extract_links expects string, test edge case
        with pytest.raises(TypeError):
            extract_links(b"https://example.com")  # This might fail or not
    
    def test_message_dataclass_defaults(self):
        """Test Message dataclass instantiation with defaults."""
        msg = Message()  # All fields should default to None
        
        assert msg.header is None
        assert msg.date is None
        assert msg.sender is None
        assert msg.recipients is None
        assert msg.subject is None
        assert msg.body is None
        assert msg.attachments is None
        assert msg.links is None


class TestPerformanceEdgeCases:
    """Test performance-related edge cases."""
    
    def test_extract_links_large_text(self):
        """Test link extraction with very large text."""
        large_url = "https://" + "very-long-domain-name-" * 100 + ".com"
        text = f"Visit {large_url} for more information"
        
        links = extract_links(text)
        assert large_url in links
    
    def test_message_with_many_recipients(self):
        """Test message with many recipients."""
        many_recipients = [f"user{i}@example.com" for i in range(100)]
        msg = Message(recipients=many_recipients)
        
        # Should not crash
        msg.print_basic_info()
    
    def test_message_with_many_links(self):
        """Test message with many links."""
        many_links = [f"https://example{i}.com/page" for i in range(50)]
        msg = Message(links=many_links)
        
        # Should not crash
        msg.print_links()


if __name__ == "__main__":
    pytest.main([__file__])
