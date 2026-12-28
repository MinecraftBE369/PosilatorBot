import asyncio
from aiogram import F, Router
from aiogram.types import Message
from utils.user_utils import get_user_mention

router = Router()

@router.message(F.text.lower() == "помыть посуду")
async def cmd_posuda(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    msg = await message.reply(f"{user} моет посуду 🧼", parse_mode="HTML")
    for text in [f"{user} моет посуду.. 🧼", f"{user} моет посуду... 🧼", f"{user} помыл посуду! 🎉"]:
        await asyncio.sleep(1)
        await msg.edit_text(text, parse_mode="HTML")

@router.message(F.text.lower() == "повеситься")
async def cmd_povesitsa(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    steps = [
        f"{user}, Ну ты сам выбрал(а) такой путь...",
        "*сходил на кухню и взял стул* Держи стул, ща принесу остальное...",
        "*сходил в ванну и взял мыло, по пути зашел в кладовку и взял веревку* Держи остальное сам организуешь, но прежде чем это делать, всё же хорошо подумай",
        "В мыслях: «не ну а хули терять, я никому не нужен(а)..» *все приготовил(а), надел(а) петлю и повесился(лась)*",
        "Ну вот и все..",
        "Не плохая история вышла...",
        f"{user} Повесился(лась) ну и.. умер(ла).."
    ]
    msg = await message.reply(steps[0], parse_mode="HTML")
    delays = [1.5, 2, 2, 2, 1.5, 2.5]
    for i, text in enumerate(steps[1:]):
        await asyncio.sleep(delays[i])
        await msg.edit_text(text, parse_mode="HTML")

@router.message(F.text.lower() == "застрелиться")
async def cmd_zastrel(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    msg = await message.reply(f"{user} застрелился.. 🔫", parse_mode="HTML")
    await asyncio.sleep(2)
    await msg.edit_text(f"мдааа, пиздец... {user} застрелился.. Ну, помянем, хули..", parse_mode="HTML")

@router.message(F.text.lower() == "сгореть")
async def cmd_sgoret(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    await message.reply(f"{user} сжёг себя до тла.. 🔥", parse_mode="HTML")

@router.message(F.text.lower() == "отравиться")
async def cdm_otrava(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    msg = await message.reply(f"{user} взял(а) отраву и выпил(а)..", parse_mode="HTML")
    await asyncio.sleep(2)
    await msg.edit_text(f"2 секунды... Раздался грохот.. {user} отравил(а) себя..", parse_mode="HTML")

@router.message(F.text.lower() == "вскрыться")
async def cmd_vskritie(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    msg = await message.reply(f"{user} достал(а) нож, приложил(а) к руке..", parse_mode="HTML")
    await asyncio.sleep(2)
    await msg.edit_text(f"{user} 2 секунды собирался(лась) с мыслями..", parse_mode="HTML")
    await asyncio.sleep(2)
    await msg.edit_text(f"Еще 2 секунды и {user} вскрылся(лась).. 🩸🔪", parse_mode="HTML")

@router.message(F.text.lower() == "накуриться")
async def cmd_nakuritsa(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    await message.reply(f"{user} взял(а) пачку сигарет и начал(а) курить..", parse_mode="HTML")
    await message.answer_animation(animation="CgACAgIAAyEFAAMBBP-ZRwACGtVqcfTc0XYGEdUILNx464mBgcihhQACfGgAApkNMEq_DFlfloovtz0E")
    await asyncio.sleep(2)
    await message.reply(f"Спустя 20 минут {user} выкурил всю пачку и спустя время упал на пол и умер...", parse_mode="HTML")

@router.message(F.text.lower() == "продать на органы")
async def cmd_sell(message: Message):
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply("Нужно ответить на сообщение того, кого хочешь продать!")

    seller = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    target = get_user_mention(message.reply_to_message.from_user.id, message.reply_to_message.from_user.first_name, message.reply_to_message.from_user.username)

    await message.reply(f"{seller} продал на органы {target}..", parse_mode="HTML")

@router.message(F.text.lower() == "посрать")
async def shit_plus_gif(message: Message):
    user = get_user_mention(message.from_user.id, message.from_user.first_name, message.from_user.username)
    await message.reply(f"{user} посрал... ", parse_mode="HTML")
    await message.reply_animation(animation="CgACAgQAAyEFAASDJ54NAAEBaJVpus7XJyIz7n8IEEBWM1jGkBMu_wACNAMAAgE8BFOPqHBW3YJNtToE")

@router.message(F.text.lower() == "докснуть")
async def cmd_docx(message: Message):
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user
        target_mention = get_user_mention(target.id, target.first_name, target.username)
        username_str = f"@{target.username}" if target.username else "отсутствует"

        await message.reply(
            f"Докс на {target_mention}:\n\n"
            f"Твой user_id: `{target.id}`\n"
            f"Твой username: {username_str}\n"
            f"Твой ник: {target.first_name}\n\n"
            "Твои ФИО: сам знаешь\n"
            "ФИО твоей Мамы: сам знаешь\n"
            "ФИО твоего Папы: сам знаешь\n",
            parse_mode="HTML"
        )
    else:
        await message.reply("[ERROR] Ответь на чьё-нибудь сообщение")