"""Isolated voice-based product search package.

This package is optional and self-contained. It can be imported and its router
included without modifying existing modules. All functionality related to
voice commands, speech-to-text, intent parsing, SERP API querying, and response
formatting lives here.
"""

__all__ = [
    "config",
    "asr_adapter",
    "command_parser",
    "query_executor",
    "response_formatter",
    "events",
    "router",
]
