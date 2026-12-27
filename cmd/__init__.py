from aiogram import Router

from .file_id import router as fir
from .hello import router as hr
from .ai.handlers import router as ar
from .user import router as ur

router = Router()

router.include_router(fir)
router.include_router(hr)
router.include_router(ar)

# всегда последним
router.include_router(ur)