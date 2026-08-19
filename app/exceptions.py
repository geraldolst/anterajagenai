"""
Custom HTTP exception that returns the error body directly as-is,
without wrapping it in FastAPI's default {"detail": ...} envelope.

Usage:
    raise WalletException(status_code=400, message="Balance is not enough")
"""
from fastapi import Request
from fastapi.responses import JSONResponse


class WalletException(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message


async def wallet_exception_handler(request: Request, exc: WalletException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.message},
    )
