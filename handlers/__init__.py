from __future__ import annotations

from aiogram import Dispatcher

from config import Settings
from services.business_connections import BusinessConnectionRegistry
from services.openai_service import OpenAIService

from .business import build_business_router
from .common import build_common_router
from .errors import build_error_router


def setup_dispatcher(
    dispatcher: Dispatcher,
    settings: Settings,
    ai_service: OpenAIService,
    connection_registry: BusinessConnectionRegistry,
) -> None:
    dispatcher.include_router(build_error_router())
    dispatcher.include_router(build_common_router(ai_service=ai_service))
    dispatcher.include_router(
        build_business_router(
            settings=settings,
            ai_service=ai_service,
            connection_registry=connection_registry,
        )
    )
