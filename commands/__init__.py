from aiogram import Router
from .user.fun import router as fun_router
from .user.council import router as council_router
from .user.profile import router as profile_router
from .admin.ranks import router as rank_router
from .admin.random_mute import router as rand_router
from .admin.mute import router as mute_router

router = Router()
router.include_router(fun_router)
router.include_router(council_router)
router.include_router(profile_router)
router.include_router(rank_router)
router.include_router(rand_router)
router.include_router(mute_router)