from __future__ import annotations

from io import BytesIO
from typing import List

from PIL import Image, ImageOps


MAX_IMAGE_PIXELS = 20_000_000
TILE_SIZE = 512
MAX_TILE_BYTES = 512 * 1024


class ImageSplitError(ValueError):
    """Raised when an image cannot be safely split into sticker tiles."""


def split_image(image_data: bytes, columns: int = 3, rows: int = 3) -> List[bytes]:
    if not 1 <= columns <= 10 or not 1 <= rows <= 10:
        raise ImageSplitError("Сетка должна быть от 1×1 до 10×10.")

    try:
        with Image.open(BytesIO(image_data)) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ImageSplitError("Изображение слишком большое.")
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.load()
    except ImageSplitError:
        raise
    except (OSError, Image.DecompressionBombError) as error:
        raise ImageSplitError("Не удалось прочитать изображение.") from error

    if image.width < columns or image.height < rows:
        raise ImageSplitError("Для выбранной сетки изображение слишком маленькое.")

    tiles: List[bytes] = []
    for row in range(rows):
        top = row * image.height // rows
        bottom = (row + 1) * image.height // rows
        for column in range(columns):
            left = column * image.width // columns
            right = (column + 1) * image.width // columns
            crop = image.crop((left, top, right, bottom))
            crop.thumbnail((TILE_SIZE, TILE_SIZE), Image.Resampling.LANCZOS)

            tile = Image.new("RGBA", (TILE_SIZE, TILE_SIZE), (0, 0, 0, 0))
            tile.alpha_composite(
                crop,
                ((TILE_SIZE - crop.width) // 2, (TILE_SIZE - crop.height) // 2),
            )
            for quality in (85, 75, 65, 55, 45, 35, 25):
                output = BytesIO()
                tile.save(output, format="WEBP", quality=quality, method=6)
                if output.tell() <= MAX_TILE_BYTES:
                    tiles.append(output.getvalue())
                    break
            else:
                raise ImageSplitError("Не удалось уменьшить размер одного из тайлов до 512 КБ.")

    return tiles
