from __future__ import annotations

import logging

from aiogram import Router
from aiogram.types.error_event import ErrorEvent

logger = logging.getLogger(__name__)


def build_error_router() -> Router:
    router = Router(name="errors")

    @router.errors()
    async def handle_error(event: ErrorEvent) -> bool:
        logger.exception("Unhandled error while processing update", exc_info=event.exception)
        return True

    return router
