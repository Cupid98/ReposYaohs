"""业务异常与全局异常处理。"""
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.response import fail


class BizError(Exception):
    def __init__(self, message: str, code: int = 1, status: int = 400):
        self.message = message
        self.code = code
        self.status = status
        super().__init__(message)


def register_exception_handlers(app) -> None:
    @app.exception_handler(BizError)
    async def _biz_handler(_: Request, exc: BizError):
        return JSONResponse(status_code=exc.status, content=fail(exc.message, exc.code))

    @app.exception_handler(Exception)
    async def _unhandled_handler(_: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content=fail(f"服务器内部错误：{type(exc).__name__}", 500),
        )
