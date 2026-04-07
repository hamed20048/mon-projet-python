"""
memory/short_term.py
=====================
Mémoire court terme : historique de la conversation LLM en cours.
Gère automatiquement la limite de tokens (trim intelligent).
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

logger = logging.getLogger(__name__)

MAX_MESSAGES = 30   # garder les N derniers messages pour ne pas dépasser la fenêtre LLM

RoleType = Literal["user", "assistant"]


@dataclass
class Message:
    role:      RoleType
    content:   str | list   # str pour texte, list pour tool_use blocks
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class ShortTermMemory:
    def __init__(self):
        self._messages: list[Message] = []

    def add(self, role: RoleType, content: str | list):
        self._messages.append(Message(role=role, content=content))
        self._trim()

    def _trim(self):
        """Garde uniquement les MAX_MESSAGES derniers messages."""
        if len(self._messages) > MAX_MESSAGES:
            # Toujours garder le premier message (contexte initial)
            self._messages = self._messages[:1] + self._messages[-(MAX_MESSAGES - 1):]
            logger.debug(f"Historique trimé à {MAX_MESSAGES} messages")

    def get_messages_for_llm(self) -> list[dict]:
        """Format attendu par l'API Anthropic."""
        result = []
        for msg in self._messages:
            if isinstance(msg.content, list):
                result.append({"role": msg.role, "content": msg.content})
            else:
                result.append({"role": msg.role, "content": str(msg.content)})
        return result

    def clear(self):
        self._messages = []

    def __len__(self):
        return len(self._messages)

    @property
    def last_assistant_message(self) -> str | None:
        for msg in reversed(self._messages):
            if msg.role == "assistant":
                return str(msg.content)
        return None
