"""Read (and, for the founder, store) a mailbox password in Windows Credential Manager, with no third-party package.

The password is stored by the FOUNDER (store-credential prompts with getpass; no session ever types or sees it). The draft writer reads it
here and passes it straight to the IMAP login; it is never printed, logged, written to a file or put in an environment variable.
"""
from __future__ import annotations

import ctypes
import getpass
import sys
from ctypes import wintypes

CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2


class CredentialUnavailable(RuntimeError):
    """The credential is missing or cannot be read: nothing is written to the mailbox."""


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FILETIME), ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
    ]


def _advapi():
    if sys.platform != "win32":
        raise CredentialUnavailable("Windows Credential Manager is only available on Windows")
    lib = ctypes.WinDLL("advapi32", use_last_error=True)
    lib.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_CREDENTIAL))]
    lib.CredReadW.restype = wintypes.BOOL
    lib.CredWriteW.argtypes = [ctypes.POINTER(_CREDENTIAL), wintypes.DWORD]
    lib.CredWriteW.restype = wintypes.BOOL
    lib.CredFree.argtypes = [ctypes.c_void_p]
    lib.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    lib.CredDeleteW.restype = wintypes.BOOL
    return lib


def read(target: str) -> tuple[str, str]:
    """(user name, password) stored under the target name. Raises CredentialUnavailable; the message never contains the password."""
    lib = _advapi()
    ptr = ctypes.POINTER(_CREDENTIAL)()
    if not lib.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(ptr)):
        raise CredentialUnavailable(f"credential {target!r} not found: the founder stores it once with 'store-credential'")
    try:
        cred = ptr.contents
        blob = bytes(ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize))
        return cred.UserName or "", blob.decode("utf-16-le")
    except Exception:
        raise CredentialUnavailable(f"credential {target!r} could not be decoded") from None
    finally:
        lib.CredFree(ptr)


def write(target: str, user: str, password: str) -> None:
    lib = _advapi()
    blob = password.encode("utf-16-le")
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    cred = _CREDENTIAL()
    cred.Type, cred.TargetName, cred.UserName = CRED_TYPE_GENERIC, target, user
    cred.CredentialBlobSize, cred.CredentialBlob, cred.Persist = len(blob), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)), CRED_PERSIST_LOCAL_MACHINE
    if not lib.CredWriteW(ctypes.byref(cred), 0):
        raise CredentialUnavailable("could not store the credential")


def delete(target: str) -> None:
    _advapi().CredDeleteW(target, CRED_TYPE_GENERIC, 0)


def prompt_and_store(target: str, user: str) -> None:
    """Run by the founder in his own terminal: prompts for the password (hidden) and stores it. Prints nothing secret."""
    password = getpass.getpass(f"Mailbox password for {user} (typed hidden, stored in Windows Credential Manager as {target}): ")
    if not password:
        raise CredentialUnavailable("empty password: nothing stored")
    write(target, user, password)
