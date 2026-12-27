from aiogram import Router

from .file_id import router as fir
from .hello import router as hr

router = Router()

router.include_router(fir)
router.include_router(hr)