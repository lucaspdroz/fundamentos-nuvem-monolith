from fastapi import status


class AppError(Exception):
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN


class UnprocessableError(AppError):
    status_code = 422


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT


class DuplicateRecordError(ConflictError):
    pass
