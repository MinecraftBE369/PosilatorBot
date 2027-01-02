from aiogram import Router

from .hello import router as hr
from .file_id import router as fr
from .ai.handlers import router as ahr
from .user import router as ur
from .ranks import router as rr
from .access import router as acr
from .chat_setup import router as csr
from .ban import router as br
from .mute import router as mr
from .misc import router as mir
from .mode import router as mor
from .fun.actions import router as far
from .fun.dice import router as fdr
from .fun.insults import router as fir
from .fun.misc import router as fmr

router = Router()

router.include_router(hr)
router.include_router(fr)
router.include_router(ahr)
router.include_router(br)
router.include_router(mr)
router.include_router(mir)
router.include_routers(far, fdr, fir, fmr)
router.include_router(mor)
router.include_router(rr)
router.include_router(acr)
router.include_router(csr)

# всегда последним
router.include_router(ur)