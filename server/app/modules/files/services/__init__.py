"""Use FileService from future domain modules; never import Boto3 there."""

from app.modules.files.services.files import FileService

__all__ = ["FileService"]
