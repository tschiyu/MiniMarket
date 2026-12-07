"""Windows per-user generic credential. No plaintext file fallback."""
import ctypes as c
from ctypes import wintypes as w
import sys
import os

TARGET = 'MiniMarket/FugleAPIKey'
GENERIC = 1
NOT_FOUND = 1168

class Credential(c.Structure):
    _fields_ = [('Flags',w.DWORD),('Type',w.DWORD),('TargetName',w.LPWSTR),
                ('Comment',w.LPWSTR),('LastWritten',w.FILETIME),('CredentialBlobSize',w.DWORD),
                ('CredentialBlob',c.POINTER(c.c_ubyte)),('Persist',w.DWORD),('AttributeCount',w.DWORD),
                ('Attributes',c.c_void_p),('TargetAlias',w.LPWSTR),('UserName',w.LPWSTR)]


def available():
    return sys.platform == 'win32'


def api():
    if not available(): raise OSError('Windows Credential Manager unavailable')
    dll=c.WinDLL('Advapi32',use_last_error=True)
    for name,args in [('CredReadW',[w.LPCWSTR,w.DWORD,w.DWORD,c.POINTER(c.POINTER(Credential))]),
                      ('CredWriteW',[c.POINTER(Credential),w.DWORD]),('CredDeleteW',[w.LPCWSTR,w.DWORD,w.DWORD])]:
        fn=getattr(dll,name); fn.argtypes=args; fn.restype=w.BOOL
    dll.CredFree.argtypes=[c.c_void_p]; dll.CredFree.restype=None
    return dll


def read(target=TARGET):
    dll=api(); ptr=c.POINTER(Credential)()
    if not dll.CredReadW(target,GENERIC,0,c.byref(ptr)):
        err=c.get_last_error()
        if err==NOT_FOUND: return ''
        raise OSError(err,'Credential read failed')
    try:
        cred=ptr.contents
        if not 0<cred.CredentialBlobSize<=2560: return ''
        return c.string_at(cred.CredentialBlob,cred.CredentialBlobSize).decode('utf-8').strip()
    finally: dll.CredFree(ptr)


def write(value,target=TARGET):
    data=value.strip().encode('utf-8')
    if not 0<len(data)<=2560 or b'\x00' in data: raise ValueError('Invalid credential length')
    dll=api(); buf=(c.c_ubyte*len(data)).from_buffer_copy(data)
    cred=Credential(Type=GENERIC,TargetName=target,CredentialBlobSize=len(data),CredentialBlob=buf,Persist=2,UserName='Fugle')
    try:
        if not dll.CredWriteW(c.byref(cred),0): raise OSError(c.get_last_error(),'Credential write failed')
    finally: c.memset(buf,0,len(data))


def delete(target=TARGET):
    dll=api()
    if not dll.CredDeleteW(target,GENERIC,0):
        err=c.get_last_error()
        if err!=NOT_FOUND: raise OSError(err,'Credential delete failed')


def initial_key():
    # Explicitly saved credential wins; environment is the compatibility fallback.
    if available():
        try:
            value=read()
            if value: return value,'vault'
        except (OSError,UnicodeError):
            return os.getenv('FUGLE_API_KEY','').strip(),'error'
    value=os.getenv('FUGLE_API_KEY','').strip()
    return value,'environment' if value else 'none'
