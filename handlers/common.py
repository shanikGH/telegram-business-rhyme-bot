from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from services.openai_service import OpenAIService, OpenAIServiceError

logger = logging.getLogger(__name__)


def build_common_router(ai_service: OpenAIService) -> Router:
    router = Router(name="common")

    @router.message(CommandStart())
    async def handle_start(message: Message) -> None:
        text = (
            "Залетай без суеты, тут ритм живой,\n"
            "Но business mode для бота будет ход прямой.\n"
            "Подключи Telegram Business и дай мне чат,\n"
            "Тогда ответы полетят как автомат."
        )
        await message.answer(text)

    @router.message(Command("reset"))
    async def handle_reset(message: Message) -> None:
        conversation_key = f"private:{message.chat.id}"
        await ai_service.reset_conversation(conversation_key)
        await message.answer(
            "Контекст снесён, лист снова чист,\n"
            "Пиши по новой, будет быстрый свист."
        )

    @router.message()
    async def handle_private_message(message: Message) -> None:
        if not message.text and not message.caption:
            await message.answer(
                "Без текста сигнал прилетел, я понял ход,\n"
                "Но кинь слова, и сразу выдам рифм-ответ в народ."
            )
            return

        user_input = message.text or message.caption or ""
        conversation_key = f"private:{message.chat.id}"
        logger.info("Handling private message for chat=%s", message.chat.id)
        try:
            reply = await ai_service.generate_reply(
                conversation_key=conversation_key,
                user_input=user_input,
            )
        except OpenAIServiceError:
            logger.exception("Failed to answer private chat=%s", message.chat.id)
            await message.answer(
                "Сейчас канал шумит, ответ не пробил,\n"
                "Кинь сообщение позже, я ритм не забыл."
            )
            return

        await message.answer(reply)

    return router
