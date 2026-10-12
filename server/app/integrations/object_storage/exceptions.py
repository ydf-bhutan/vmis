class ObjectStorageError(Exception):
    """Safe, provider-neutral failure; never includes signed URLs or SDK details."""


class ObjectStorageUnavailable(ObjectStorageError):
    pass


class ObjectNotFound(ObjectStorageError):
    pass


class ObjectChanged(ObjectStorageError):
    pass


class MultipartUploadFailed(ObjectStorageError):
    pass


class PresignFailed(ObjectStorageError):
    pass


class ObjectDeleteFailed(ObjectStorageError):
    pass


class ObjectUploadFailed(ObjectStorageError):
    pass
