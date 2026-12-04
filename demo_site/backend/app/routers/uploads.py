from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, UploadFile

from .. import messages
from ..config import Settings, get_app_settings
from ..errors import ApiError
from ..responses import success
from ..schemas import ApiResponse, UploadedFile
from ..security import require_writer

router = APIRouter(prefix="/uploads", tags=["文件上传"])

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
GIF_SIGNATURES = (b"GIF87a", b"GIF89a")


def detect_image(content: bytes) -> tuple[str, str] | None:
    if content.startswith(PNG_SIGNATURE):
        return "png", "image/png"
    if content.startswith(JPEG_SIGNATURE):
        return "jpg", "image/jpeg"
    if content.startswith(GIF_SIGNATURES[0]) or content.startswith(GIF_SIGNATURES[1]):
        return "gif", "image/gif"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


@router.post(
    "/product-image",
    response_model=ApiResponse[UploadedFile],
    summary="上传商品图片（本地存储，最大 2MB）",
)
async def upload_product_image(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_app_settings),
    _writer=Depends(require_writer),
):
    content = await file.read(settings.max_upload_size + 1)
    if len(content) > settings.max_upload_size:
        raise ApiError(422, messages.PRODUCT_IMAGE_INVALID)
    detected = detect_image(content)
    if detected is None:
        raise ApiError(422, messages.PRODUCT_IMAGE_INVALID)
    extension, content_type = detected
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{extension}"
    (upload_dir / filename).write_bytes(content)
    return success(
        {
            "filename": filename,
            "url": f"/uploads/{filename}",
            "size": len(content),
            "content_type": content_type,
        },
        messages.PRODUCT_IMAGE_UPLOADED,
    )
