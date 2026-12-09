"""Local-only command line for synthetic demo, integrity checks and backup."""
import argparse,getpass,json,os
from pathlib import Path
from secure_v08 import LocalWorkspace,audit_workspace,encrypt_backup,restore_backup
from suite_v08 import verify_bundle
from demo_v08 import demo

def main():
    os.umask(0o077);p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('demo','audit','backup'):
        s=sub.add_parser(cmd);s.add_argument('--workspace',required=True)
        if cmd=='demo':s.add_argument('--templates',required=True)
        if cmd=='backup':s.add_argument('--output',required=True)
    s=sub.add_parser('restore');s.add_argument('--archive',required=True);s.add_argument('--destination',required=True)
    s=sub.add_parser('verify');s.add_argument('--bundle',required=True)
    a=p.parse_args()
    if a.cmd=='restore':print(restore_backup(a.archive,a.destination,getpass.getpass('Backup passphrase: ')));return
    if a.cmd=='verify':
        ok=verify_bundle(a.bundle);print(json.dumps({'hashes_match':ok}));raise SystemExit(0 if ok else 1)
    w=LocalWorkspace(a.workspace)
    try:
        if a.cmd=='demo':result=demo(w,a.templates)
        elif a.cmd=='audit':result=audit_workspace(w)
        else:
            password=getpass.getpass('Backup passphrase: ')
            if password!=getpass.getpass('Repeat passphrase: '):raise ValueError('Passphrase mismatch')
            result=encrypt_backup(w,a.output,password)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if result.get('ok') is False:raise SystemExit(1)
    finally:w.close()
if __name__=='__main__':main()
