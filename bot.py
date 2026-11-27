from __future__ import annotations

import logging
import os
import re
import time
from io import BytesIO
from typing import Optional, Tuple

from dotenv import load_dotenv
from telegram import InputFile, InputSticker, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.error import TelegramError

from image_splitter import ImageSplitError, split_image


MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
DEFAULT_GRID = (3, 3)
logger = logging.getLogger(__name__)

load_dotenv()


def parse_grid(value: str) -> Optional[Tuple[int, int]]:
    match = re.fullmatch(r"\s*(\d{1,2})\s*[xх×]\s*(\d{1,2})\s*", value, re.IGNORECASE)
    if not match:
        return None
    columns, rows = (int(match.group(1)), int(match.group(2)))
    if not 1 <= columns <= 10 or not 1 <= rows <= 10 or columns * rows > 50:
        return None
    return columns, rows


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "Пришлите изображение — я разрежу его на плитки и создам набор "
            "премиум-эмодзи.\n"
            "По умолчанию используется сетка 3×3. Чтобы изменить её, отправьте "
            "/grid 4x4 (максимум 50 эмодзи в наборе).\n\n"
            "Для создания набора у вашего аккаунта должны быть права на создание "
            "пользовательских эмодзи; в некоторых случаях требуется Telegram Premium."
        )


async def set_grid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if len(context.args) != 1:
        await update.message.reply_text("Укажите размер сетки, например: /grid 3x3")
        return

    grid = parse_grid(context.args[0])
    if grid is None:
        await update.message.reply_text(
            "Размер сетки: от 1x1 до 10x10, максимум 50 эмодзи в наборе."
        )
        return
    context.user_data["grid"] = grid
    await update.message.reply_text(f"Готово. Буду использовать сетку {grid[0]}×{grid[1]}.")


async def receive_image(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if not message or not message.from_user:
        return

    image = message.photo[-1] if message.photo else message.document
    if image is None:
        await message.reply_text("Пришлите изображение как фото или файл.")
        return
    if message.document and not (message.document.mime_type or "").startswith("image/"):
        await message.reply_text("Этот файл не похож на изображение. Пришлите фото или файл изображения.")
        return
    if image.file_size and image.file_size > MAX_DOWNLOAD_BYTES:
        await message.reply_text("Файл слишком большой. Максимальный размер — 20 МБ.")
        return

    status = await message.reply_text("Обрабатываю изображение…")
    try:
        telegram_file = await context.bot.get_file(image.file_id)
        image_data = bytes(await telegram_file.download_as_bytearray())
        if len(image_data) > MAX_DOWNLOAD_BYTES:
            await status.edit_text("Файл слишком большой. Максимальный размер — 20 МБ.")
            return

        columns, rows = context.user_data.get("grid", DEFAULT_GRID)
        tiles = split_image(image_data, columns, rows)

        bot_user = await context.bot.get_me()
        if not bot_user.username:
            raise RuntimeError("У бота не задан username.")
        set_name = _make_set_name(message.from_user.id, bot_user.username)
        stickers = [
            InputSticker(
                sticker=InputFile(BytesIO(tile), filename=f"tile_{index}.webp"),
                emoji_list=["😀"],
                format="static",
            )
            for index, tile in enumerate(tiles, start=1)
        ]

        await context.bot.create_new_sticker_set(
            user_id=message.from_user.id,
            name=set_name,
            title=f"Мозаика {columns}×{rows}",
            stickers=stickers,
            sticker_type="custom_emoji",
        )
        await status.edit_text(
            f"Набор готов: https://t.me/addemoji/{set_name}\n"
            f"Получилось эмодзи: {len(tiles)}."
        )
    except ImageSplitError as error:
        await status.edit_text(str(error))
    except TelegramError as error:
        logger.exception("Failed to create a custom emoji set for user %s", message.from_user.id)
        await status.edit_text(
            "Telegram не смог создать набор: "
            f"{error}\nПроверьте, что у аккаунта есть право создавать пользовательские эмодзи."
        )


def _make_set_name(user_id: int, bot_username: str) -> str:
    suffix = f"_by_{bot_username.lower()}"
    prefix = f"mosaic_{user_id}_{int(time.time())}"
    return f"{prefix[: 64 - len(suffix)]}{suffix}"


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Установите переменную окружения TELEGRAM_BOT_TOKEN.")

    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=logging.INFO,
    )
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("grid", set_grid))
    application.add_handler(
        MessageHandler(filters.PHOTO | filters.Document.IMAGE, receive_image)
    )
    application.run_polling()


if __name__ == "__main__":
    main()
