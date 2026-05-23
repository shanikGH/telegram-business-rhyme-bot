from __future__ import annotations

import logging

from aiogram import Bot, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command
from aiogram.types import BusinessConnection, BusinessMessagesDeleted, Message

from config import Settings
from services.business_connections import BusinessConnectionRegistry, BusinessConnectionSnapshot
from services.openai_service import OpenAIService, OpenAIServiceError

logger = logging.getLogger(__name__)


def build_business_router(
    settings: Settings,
    ai_service: OpenAIService,
    connection_registry: BusinessConnectionRegistry,
) -> Router:
    router = Router(name="business")

    @router.business_connection()
    async def handle_business_connection(connection: BusinessConnection) -> None:
        await connection_registry.upsert(connection)
        logger.info(
            "Business connection updated: id=%s enabled=%s can_reply=%s",
            connection.id,
            connection.is_enabled,
            getattr(connection, "can_reply", None),
        )
        if not connection.is_enabled:
            await ai_service.reset_business_connection(connection.id)

    @router.deleted_business_messages()
    async def handle_deleted_business_messages(event: BusinessMessagesDeleted) -> None:
        logger.info(
            "Business messages deleted: connection=%s chat=%s count=%s",
            event.business_connection_id,
            event.chat.id,
            len(event.message_ids),
        )

    @router.edited_business_message()
    async def handle_edited_business_message(message: Message) -> None:
        logger.info(
            "Edited business message received: connection=%s chat=%s message=%s",
            message.business_connection_id,
            message.chat.id,
            message.message_id,
        )

    @router.business_message(Command("reset"))
    async def handle_business_reset(message: Message, bot: Bot) -> None:
        if not message.business_connection_id:
            return

        conversation_key = make_business_conversation_key(message)
        await ai_service.reset_conversation(conversation_key)
        await send_business_text(
            bot=bot,
            message=message,
            text="Память сброшена, дальше чистый лист,\nПиши заново, и ритм снова быстр.",
        )

    @router.business_message()
    async def handle_business_message(message: Message, bot: Bot) -> None:
        if not message.business_connection_id:
            logger.warning("Business message without business_connection_id")
            return

        if should_skip_business_message(message):
            return

        connection = await ensure_connection(
            bot=bot,
            registry=connection_registry,
            business_connection_id=message.business_connection_id,
        )
        if connection and not connection.is_enabled:
            logger.info("Connection %s is disabled, skip reply", connection.id)
            return

        if connection and connection.can_reply is False:
            logger.info("Connection %s cannot reply right now", connection.id)
            return

        user_input = extract_user_input(message)
        conversation_key = make_business_conversation_key(message)

        await safe_mark_read(bot=bot, message=message)
        await bot.send_chat_action(
            chat_id=message.chat.id,
            action=ChatAction.TYPING,
            business_connection_id=message.business_connection_id,
        )

        logger.info(
            "Handling business message: connection=%s chat=%s message=%s",
            message.business_connection_id,
            message.chat.id,
            message.message_id,
        )

        try:
            reply = await ai_service.generate_reply(
                conversation_key=conversation_key,
                user_input=user_input,
            )
        except OpenAIServiceError:
            logger.exception(
                "Failed to answer business message: connection=%s chat=%s",
                message.business_connection_id,
                message.chat.id,
            )
            await send_business_text(
                bot=bot,
                message=message,
                text="Связь зашумела, ответ не дошёл,\nНо позже вернусь, и будет прикол.",
            )
            return

        await send_business_text(bot=bot, message=message, text=reply)

    return router


def should_skip_business_message(message: Message) -> bool:
    if message.from_user and message.from_user.is_bot:
        return True

    if message.sender_business_bot is not None:
        return True

    return False


def extract_user_input(message: Message) -> str:
    if message.text:
        return message.text

    if message.caption:
        return message.caption

    if message.photo:
        return "Пользователь прислал фото без подписи."

    if message.voice:
        return "Пользователь прислал голосовое сообщение без текста."

    if message.video:
        return "Пользователь прислал видео без подписи."

    if message.sticker:
        return "Пользователь прислал стикер."

    return "Пользователь отправил сообщение без текстового содержимого."


def make_business_conversation_key(message: Message) -> str:
    return f"business:{message.business_connection_id}:{message.chat.id}"


async def ensure_connection(
    bot: Bot,
    registry: BusinessConnectionRegistry,
    business_connection_id: str,
) -> BusinessConnectionSnapshot | None:
    connection = await registry.get(business_connection_id)
    if connection is not None:
        return connection

    try:
        fresh_connection = await bot.get_business_connection(business_connection_id)
    except Exception:
        logger.exception("Failed to fetch business connection %s", business_connection_id)
        return None

    await registry.upsert(fresh_connection)
    return await registry.get(business_connection_id)


async def safe_mark_read(bot: Bot, message: Message) -> None:
    if not message.business_connection_id:
        return

    try:
        await bot.read_business_message(
            business_connection_id=message.business_connection_id,
            chat_id=message.chat.id,
            message_id=message.message_id,
        )
    except Exception:
        logger.exception(
            "Failed to mark business message as read: connection=%s chat=%s message=%s",
            message.business_connection_id,
            message.chat.id,
            message.message_id,
        )


async def send_business_text(bot: Bot, message: Message, text: str) -> None:
    await bot.send_message(
        chat_id=message.chat.id,
        text=text,
        business_connection_id=message.business_connection_id,
        reply_to_message_id=message.message_id,
        disable_web_page_preview=True,
    )
