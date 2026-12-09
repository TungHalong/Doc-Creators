"""Local safeguards and optional authenticated encrypted backup.
Not encryption of the working DB, not access control or security accreditation.
"""
import io, os, stat, zipfile, tempfile, sqlite3, hashlib, json
from pathlib import Path, PurePosixPath
from core import Workspace, check_file, hash_bytes
from skill_factory import protected_package
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.exceptions import InvalidTag

MAGIC=b'DC08BACKUP\x01'
LIMIT=150_000_000
COUNT=12000

def private_root(root):
    p=Path(root).expanduser()
    if p.is_symlink():raise ValueError('Workspace cannot be a symlink')
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    if os.name=='posix' and (stat.S_IMODE(p.stat().st_mode)&0o077):raise ValueError('Workspace permissions too broad; use a new private directory or chmod 700 yourself')
    return p.resolve()

def check_import(path):
    p=Path(path)
    if not p.is_file():raise ValueError('Not a regular file')
    p=check_file(p)
    if p.suffix.lower() in ('.docx','.xlsx'):
        with zipfile.ZipFile(p) as z:
            names=set()
            for i in z.infolist():
                x=PurePosixPath(i.filename)
                if x.is_absolute() or '..' in x.parts or '\\' in i.filename or i.filename in names or stat.S_ISLNK(i.external_attr>>16):raise ValueError('Unsafe office package member')
                names.add(i.filename)
        protected_package(p)
    return p

class LocalWorkspace(Workspace):
    case_only=True
    def __init__(self,root):
        p=private_root(root)
        db=p/'knowledge.sqlite3'
        if db.is_symlink():raise ValueError('Database symlink rejected')
        super().__init__(p)
        if os.name=='posix':db.chmod(0o600)
    def import_source(self,path,*a,**kw):return super().import_source(check_import(path),*a,**kw)
    def update_template(self,id,path,*a,**kw):return super().update_template(id,check_import(path),*a,**kw)
    def verify(self,c,as_of):
        try:
            s=self.get('source',c['id']);p=(self.root/s['object']).resolve()
            if not p.is_relative_to(self.root/'objects'):return False
        except (KeyError,TypeError,ValueError):return False
        return super().verify(c,as_of)

def audit_workspace(ws):
    result={'database_integrity':ws.db.execute('PRAGMA integrity_check').fetchone()[0],'bad_records':[],'bad_objects':[],'permissions_private':os.name=='posix' and not (stat.S_IMODE(ws.root.stat().st_mode)&0o077)}
    for kind,id,version in ws.db.execute('SELECT kind,id,version FROM versions'):
        try:
            row=ws.get(kind,id,version)
            if 'object' in row:
                p=(ws.root/row['object']).resolve();h=row.get('sha256') or row.get('source_hash')
                if not p.is_relative_to(ws.root) or not p.is_file() or not h or hash_bytes(p.read_bytes())!=h:result['bad_objects'].append([kind,id,version])
        except (ValueError,KeyError,TypeError,OSError):result['bad_records'].append([kind,id,version])
    result['ok']=result['database_integrity']=='ok' and not result['bad_records'] and not result['bad_objects'];return result

def key(password,salt):
    if not isinstance(password,str) or len(password)<12 or len(password)>1024:raise ValueError('Backup passphrase requires at least 12 characters')
    return Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode())

def encrypt_backup(ws,dest,password):
    """Offline single-user snapshot; do not edit workspace during backup."""
    dest=Path(dest).expanduser();dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists() or dest.is_symlink() or dest.resolve().is_relative_to(ws.root):raise ValueError('Choose new backup outside workspace')
    if ws.db.in_transaction:raise ValueError('Finish transaction first')
    if not audit_workspace(ws)['ok']:raise ValueError('Workspace integrity check failed')
    data=ws.db.serialize();size=len(data);count=1;buf=io.BytesIO()
    if size>LIMIT:raise ValueError('Database exceeds backup size limit')
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('knowledge.sqlite3',data)
        for p in sorted(ws.root.rglob('*')):
            if p.is_symlink():raise ValueError('Backup refuses symlinks')
            if p.is_dir():
                count+=1
                if count>COUNT:raise ValueError('Too many backup members')
                z.writestr(p.relative_to(ws.root).as_posix()+'/',b'');continue
            if not p.is_file() or p.name in ('knowledge.sqlite3','knowledge.sqlite3-wal','knowledge.sqlite3-shm','knowledge.sqlite3-journal'):continue
            size+=p.stat().st_size;count+=1
            if size>LIMIT or count>COUNT:raise ValueError('Backup size limit exceeded; use approved volume backup')
            z.write(p,p.relative_to(ws.root).as_posix())
    salt=os.urandom(16);nonce=os.urandom(12);head=MAGIC+salt+nonce
    payload=head+AESGCM(key(password,salt)).encrypt(nonce,buf.getvalue(),head)
    fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:f.write(payload);f.flush();os.fsync(f.fileno())
    except BaseException:dest.unlink(missing_ok=True);raise
    return {'path':str(dest),'sha256':hash_bytes(payload),'files':count,'encrypted':True}

def restore_backup(path,dest,password):
    p=Path(path);dest=Path(dest).expanduser();headlen=len(MAGIC)+28
    if dest.exists() or dest.is_symlink() or p.stat().st_size>LIMIT+5_000_000:raise ValueError('New destination required or archive too large')
    raw=p.read_bytes();head=raw[:headlen]
    if not head.startswith(MAGIC) or len(head)!=headlen:raise ValueError('Not a DC encrypted backup')
    salt=head[len(MAGIC):len(MAGIC)+16];nonce=head[-12:]
    try:plain=AESGCM(key(password,salt)).decrypt(nonce,raw[headlen:],head)
    except InvalidTag as e:raise ValueError('Wrong password or modified backup') from e
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.restore_') as tmp:
        root=Path(tmp)/'workspace';root.mkdir(mode=0o700)
        with zipfile.ZipFile(io.BytesIO(plain)) as z:
            members=z.infolist()
            if len(members)>COUNT or sum(x.file_size for x in members)>LIMIT:raise ValueError('Backup limits exceeded')
            seen=set()
            for i in members:
                path=PurePosixPath(i.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in i.filename or str(path).casefold() in seen or stat.S_ISLNK(i.external_attr>>16):raise ValueError('Unsafe backup member')
                seen.add(str(path).casefold());out=root.joinpath(*path.parts);out.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                if i.is_dir():out.mkdir(mode=0o700,exist_ok=True);continue
                with open(out,'xb') as f:f.write(z.read(i))
                if os.name=='posix':out.chmod(0o600)
        if not (root/'knowledge.sqlite3').is_file():raise ValueError('Backup has no database')
        ws=LocalWorkspace(root)
        try:
            if not audit_workspace(ws)['ok']:raise ValueError('Restored workspace integrity check failed')
        finally:ws.close()
        if dest.exists():raise ValueError('Destination appeared during restore')
        root.rename(dest)
    return dest
