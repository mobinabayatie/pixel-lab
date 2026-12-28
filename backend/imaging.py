from pathlib import Path
from PIL import Image, ImageOps


def compress(source: Path, destination: Path):
    with Image.open(source, formats=['JPEG', 'PNG', 'WEBP']) as image:
        if image.width * image.height > 12_000_000 or getattr(image, 'is_animated', False):
            raise ValueError('Unsupported image')
        image.thumbnail((1600, 1600))
        frame = ImageOps.exif_transpose(image).convert('RGBA')
        result = Image.new('RGB', frame.size, 'white')
        result.paste(frame, mask=frame.getchannel('A'))
        result.save(destination, format='JPEG', quality=78, optimize=True)
