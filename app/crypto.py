"""Encrypts text with Windows DPAPI: only the same Windows user can decrypt it.

No password and no key file: Windows manages the key. This protects the database
if it is copied elsewhere or read by another user, not from programs that run
under your own account.
"""
import base64
import ctypes
import sys
from ctypes import wintypes


class DecryptError(ValueError):
    pass


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(function_name: str, data: bytes) -> bytes:
    if sys.platform != "win32":
        raise OSError("TraniTasks encryption requires Windows")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    buffer = ctypes.create_string_buffer(data, len(data))
    source = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    result = _Blob()
    function = getattr(crypt32, function_name)
    ui_forbidden = 0x1
    if not function(ctypes.byref(source), None, None, None, None, ui_forbidden,
                    ctypes.byref(result)):
        raise DecryptError(f"{function_name} failed ({ctypes.get_last_error()})")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel32.LocalFree(result.data)


def encrypt(text: str) -> str:
    if not text:
        return ""
    return base64.b64encode(_dpapi("CryptProtectData", text.encode("utf-8"))).decode("ascii")


def decrypt(value: str) -> str:
    if not value:
        return ""
    try:
        return _dpapi("CryptUnprotectData", base64.b64decode(value, validate=True)).decode("utf-8")
    except ValueError as error:
        raise DecryptError(str(error)) from error
