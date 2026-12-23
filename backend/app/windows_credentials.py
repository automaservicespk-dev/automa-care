"""Read and write the Care trial credential in Windows Credential Manager."""
import ctypes
from ctypes import wintypes
import os

TARGET = "AutomaCare/CloudflareWorkersAI/Synthetic"


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)), ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
    ]


def api():
    if os.name != "nt":
        raise RuntimeError("Windows Credential Manager is required")
    library = ctypes.WinDLL("Advapi32", use_last_error=True)
    library.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
    library.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                 ctypes.POINTER(ctypes.POINTER(Credential))]
    library.CredFree.argtypes = [ctypes.c_void_p]
    return library


def save_token(token, *, target=TARGET, username="Workers AI Read"):
    if not token or len(token) > 1024 or any(c.isspace() for c in token):
        raise ValueError("Invalid token format")
    encoded = token.encode("utf-16-le")
    buffer = ctypes.create_string_buffer(encoded)
    entry = Credential()
    entry.Type = 1
    entry.TargetName = target
    entry.UserName = username
    entry.Persist = 2
    entry.CredentialBlobSize = len(encoded)
    entry.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))
    try:
        if not api().CredWriteW(ctypes.byref(entry), 0):
            raise OSError(ctypes.get_last_error(), "Credential Manager write failed")
    finally:
        ctypes.memset(buffer, 0, len(buffer))


def read_token(*, target=TARGET):
    library = api()
    entry = ctypes.POINTER(Credential)()
    if not library.CredReadW(target, 1, 0, ctypes.byref(entry)):
        raise OSError(ctypes.get_last_error(), "Credential Manager read failed")
    try:
        return ctypes.string_at(entry.contents.CredentialBlob,
                                entry.contents.CredentialBlobSize).decode("utf-16-le")
    finally:
        library.CredFree(entry)


if __name__ == "__main__":
    from getpass import getpass

    save_token(getpass("Paste Cloudflare Workers AI token (hidden): "))
    if not read_token():
        raise SystemExit("Credential verification failed")
    print("Credential stored and retrieved successfully.")
