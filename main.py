from __future__ import annotations

import asyncio
import logging

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from config import Settings, load_settings
from handlers import setup_dispatcher
from services.business_connections import BusinessConnectionRegistry
from services.openai_service import OpenAIService

logger = logging.getLogger(__name__)


async def healthcheck(_: web.Request) -> web.Response:
    return web.json_response({"ok": True})


def configure_logging(settings: Settings) -> None:
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


async def on_startup(
    bot: Bot,
    dispatcher: Dispatcher,
    settings: Settings,
    **_: object,
) -> None:
    allowed_updates = dispatcher.resolve_used_update_types()
    await bot.set_webhook(
        url=settings.webhook_url,
        allowed_updates=allowed_updates,
        secret_token=settings.webhook_secret,
        drop_pending_updates=settings.telegram_drop_pending_updates,
        max_connections=settings.telegram_webhook_max_connections,
    )
    logger.info("Webhook is set: %s", settings.webhook_url)
    logger.info("Allowed updates: %s", ", ".join(allowed_updates))


async def on_shutdown(bot: Bot, ai_service: OpenAIService, **_: object) -> None:
    await ai_service.close()
    await bot.session.close()
    logger.info("Shutdown complete")


def build_app(settings: Settings) -> web.Application:
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(link_preview_is_disabled=True),
    )
    dispatcher = Dispatcher()
    connection_registry = BusinessConnectionRegistry()
    ai_service = OpenAIService(settings=settings)

    setup_dispatcher(
        dispatcher=dispatcher,
        settings=settings,
        ai_service=ai_service,
        connection_registry=connection_registry,
    )

    dispatcher.startup.register(on_startup)
    dispatcher.shutdown.register(on_shutdown)

    app = web.Application()
    app.router.add_get("/healthz", healthcheck)

    webhook_handler = SimpleRequestHandler(
        dispatcher=dispatcher,
        bot=bot,
        handle_in_background=True,
        secret_token=settings.webhook_secret,
    )
    webhook_handler.register(app, path=settings.webhook_path)

    setup_application(
        app,
        dispatcher,
        bot=bot,
        settings=settings,
        ai_service=ai_service,
        connection_registry=connection_registry,
    )
    return app


async def main() -> None:
    settings = load_settings()
    configure_logging(settings)
    app = build_app(settings)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host=settings.host, port=settings.port)
    await site.start()

    logger.info("Server started on %s:%s", settings.host, settings.port)

    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
