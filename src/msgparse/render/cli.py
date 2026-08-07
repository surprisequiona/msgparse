"""Terminal renderers.

These take a `Message` and write to stdout. They are the terminal counterpart to
whatever the Phase 3 web frontend renders — both consume the same parse result,
neither is reachable from the model.
"""

from msgparse.model import Message

_LABEL_WIDTH = 15
_BODY_PREVIEW_CHARS = 200


def print_basic_info(msg: Message) -> None:
    """Print basic information about an email.

    Args:
        msg: The parsed message to render

    Raises:
        ValueError: If the message cannot be rendered
    """
    print("\n--- Email Information ---")
    try:
        print(f'{"Sent:":<{_LABEL_WIDTH}} {msg.date}')
        print(f'{"Sender:":<{_LABEL_WIDTH}} {msg.sender}')

        recipients_str = ", ".join(msg.recipients) if msg.recipients else "None"
        print(f'{"Recipients:":<{_LABEL_WIDTH}} {recipients_str}')

        print(f'{"Subject:":<{_LABEL_WIDTH}} {msg.subject}')

        body_preview = (
            msg.body[:_BODY_PREVIEW_CHARS] + "..."
            if msg.body and len(msg.body) > _BODY_PREVIEW_CHARS
            else msg.body or "None"
        )
        print(f'{"Body (excerpt):":<{_LABEL_WIDTH}} {body_preview}')

    except Exception as e:
        raise ValueError(f"Error retrieving email information: {e}") from e


def print_links(msg: Message) -> None:
    """Print links contained within an email.

    Args:
        msg: The parsed message to render
    """
    print("\n--- Links ---")
    if msg.links:
        for idx, link in enumerate(msg.links, start=1):
            print(f"Link {idx}: {link}")
    else:
        print("No links found.")


def print_attachments(msg: Message) -> None:
    """Print attachment names for an email.

    Args:
        msg: The parsed message to render
    """
    print("\n--- Attachments ---")
    if msg.attachments:
        for attachment in msg.attachments:
            print(f'{"Attachment:":<{_LABEL_WIDTH}} {attachment}')
    else:
        print("No attachments found.")


def print_all(msg: Message) -> None:
    """Render every section of a message.

    Args:
        msg: The parsed message to render
    """
    print_basic_info(msg)
    print_links(msg)
    print_attachments(msg)
