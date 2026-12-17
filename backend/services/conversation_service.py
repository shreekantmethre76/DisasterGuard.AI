class ConversationService:

    MAX_HISTORY_MESSAGES = 6

    MAX_MESSAGE_LENGTH = 4000

    ALLOWED_ROLES = {
        "user",
        "assistant"
    }

    def prepare_history(self, conversation_history=None):

        if conversation_history is None:
            return []

        if not isinstance(conversation_history, list):
            raise ValueError(
                "Conversation history must be a list."
            )

        cleaned_history = []

        for message in conversation_history:

            if not isinstance(message, dict):
                raise ValueError(
                    "Invalid conversation message."
                )

            role = message.get("role")

            content = message.get("content", "")

            if role not in self.ALLOWED_ROLES:
                raise ValueError(
                    "Invalid conversation role."
                )

            if not isinstance(content, str):
                raise ValueError(
                    "Message content must be text."
                )

            content = content.strip()

            if not content:
                continue

            cleaned_history.append({

                "role": role,

                "content": content[
                    :self.MAX_MESSAGE_LENGTH
                ]

            })

        return cleaned_history[
            -self.MAX_HISTORY_MESSAGES:
        ]


    def format_history(self, conversation_history=None):

        history = self.prepare_history(
            conversation_history
        )

        if not history:
            return "No previous conversation."

        formatted_messages = []

        for message in history:

            role = message["role"].upper()

            content = message["content"]

            formatted_messages.append(
                f"{role}: {content}"
            )

        return "\n\n".join(
            formatted_messages
        )


conversation_service = ConversationService()