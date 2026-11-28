from io import BytesIO

from PIL import Image


def image_bytes(format="PNG", size=(32, 24), *, animated=False):
    output = BytesIO()
    image = Image.new("RGB", size, "#cf4215")
    image.save(
        output,
        format,
        **(
            {"save_all": True, "append_images": [Image.new("RGB", size, "blue")]}
            if animated
            else {}
        ),
    )
    return output.getvalue()
