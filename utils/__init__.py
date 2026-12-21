from aiogram import Router
from utils.mode import router as mode_router
from utils.user import router as user_router
from utils.file_id import router as file_router
from utils.hello import router as hello_router
from utils.gemini import router as router_gemini
from utils.convocation import router as ping_router

router = Router()

router.include_router(mode_router)
router.include_router(file_router)
router.include_router(hello_router)
router.include_router(router_gemini)
router.include_router(ping_router)
# user_router в конце!
router.include_router(user_router)