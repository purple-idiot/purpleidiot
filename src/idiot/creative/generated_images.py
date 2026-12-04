"""Validated handoff from generated image bytes into Creative asset storage.
Pillow is optional and supplied by the images extra. Validation fully decodes
the image before storage or project metadata is changed.
"""
import io
import warnings

from ..exceptions import ProviderCapabilityError
from .models import AssetTargetType, MediaAssetCategory

_MAX_IMAGE_PIXELS = 40_000_000
_SUPPORTED_FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}

class GeneratedImageAssetError(ValueError):
    """Generated image bytes failed validation or asset registration."""

def validate_generated_image(generated_image, *, max_bytes=20 * 1024 * 1024):
    """Decode and validate a normalized AI GeneratedImage without persisting it."""
    from ..ai.image_generation import GeneratedImage
    if not isinstance(generated_image, GeneratedImage):
        raise TypeError("generated_image must be a GeneratedImage")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if len(generated_image.content) > max_bytes:
        raise GeneratedImageAssetError("generated image exceeds the configured byte limit")
    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as exc:
        raise ProviderCapabilityError("image decoding requires Pillow; install purple-idiot[images]") from exc
    expected_format = _SUPPORTED_FORMATS[generated_image.mime_type]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(generated_image.content)) as candidate:
                if candidate.format != expected_format:
                    raise GeneratedImageAssetError("decoded image format does not match its MIME type")
                width, height = candidate.size
                if width < 1 or height < 1 or width > 4096 or height > 4096 or width * height > _MAX_IMAGE_PIXELS:
                    raise GeneratedImageAssetError("decoded image dimensions exceed the supported limit")
                if generated_image.width is not None and generated_image.width != width:
                    raise GeneratedImageAssetError("declared image width does not match decoded content")
                if generated_image.height is not None and generated_image.height != height:
                    raise GeneratedImageAssetError("declared image height does not match decoded content")
                candidate.verify()
            with Image.open(io.BytesIO(generated_image.content)) as decoded:
                decoded.load()
                if decoded.size != (width, height) or decoded.format != expected_format:
                    raise GeneratedImageAssetError("image changed during decode validation")
    except GeneratedImageAssetError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise GeneratedImageAssetError("generated image is corrupt or unsafe to decode") from exc
    return width, height

class GeneratedImageAssetService:
    """Validate, store, and associate generated images with Creative characters."""
    def __init__(self, creative_service, storage, *, max_bytes=20 * 1024 * 1024):
        for name in ("import_asset", "associate_asset", "delete_asset"):
            if not callable(getattr(creative_service, name, None)):
                raise TypeError("creative_service must implement {}".format(name))
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        self.creative_service = creative_service
        self.storage = storage
        self.max_bytes = max_bytes

    def register_character_image(self, project, character_id, generated_image, *, display_name="Generated character reference", description="AI-generated character reference image", tags=("generated", "character-reference"), purpose="character_reference"):
        from ..ai.image_generation import GeneratedImage
        if not any(item.character_id == character_id for item in project.characters):
            raise ValueError("character was not found in this project")
        if not isinstance(generated_image, GeneratedImage):
            raise TypeError("generated_image must be a GeneratedImage")
        validate_generated_image(generated_image, max_bytes=self.max_bytes)
        asset = self.creative_service.import_asset(
            project, self.storage, io.BytesIO(generated_image.content), display_name,
            MediaAssetCategory.IMAGE, description=description, tags=tags, mime_type=generated_image.mime_type,
        )
        try:
            association = self.creative_service.associate_asset(
                project, asset.asset_id, AssetTargetType.CHARACTER, character_id, purpose=purpose,
            )
        except Exception:
            self.creative_service.delete_asset(project, self.storage, asset.asset_id)
            raise
        return asset, association
