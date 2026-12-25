"""Explicit local development adapter. Fresh isolated Postgres on each launch."""
import hashlib, hmac, json, secrets, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Result
from uuid import uuid4

import pgserver
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import HTTPException
from postgrest.exceptions import APIError

root=Path(__file__).resolve().parents[3]
directory=tempfile.TemporaryDirectory()
import subprocess, atexit, socket, os
bin_dir=Path(pgserver.__file__).parent/"pginstall"/"bin"
def pg(cmd,*args):
    subprocess.run([bin_dir/(cmd+(".exe" if os.name=="nt" else "")),"-D",Path(directory.name)/"pg",*args],check=True)
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
pw=secrets.token_urlsafe(32)
pwfile=Path(directory.name)/"pass"
pwfile.write_text(pw)
pg("initdb","--auth=scram-sha-256","--pwfile="+str(pwfile),"-U","postgres","--encoding=UTF8","--no-locale")
pwfile.unlink()
pg("pg_ctl","-w","-l",str(Path(directory.name)/"pg.log"),"-o",f"-h 127.0.0.1 -p {port} -c unix_socket_directories=''","start")
atexit.register(pg,"pg_ctl","-m","fast","stop")
def connect():
    return psycopg.connect(host="127.0.0.1",port=port,user="postgres",password=pw,row_factory=dict_row,autocommit=True)

with connect() as db:
    db.execute("""CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS;
    CREATE SCHEMA auth;
    CREATE TABLE auth.users(id uuid PRIMARY KEY,email text UNIQUE,raw_user_meta_data jsonb);
    CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql AS
    'SELECT current_setting(''app.uid'',true)::uuid';""")
    for file in sorted((root/'supabase/migrations').glob('*.sql')):
        db.execute(file.read_text(encoding='utf-8-sig'))
    for table in ['restaurants','dishes']:
        rows=json.loads((root/f'data/raw/{table}.json').read_text(encoding='utf8'))
        cols=list(rows[0])
        assert all(k.isidentifier() and k.isascii() for k in cols)
        with db.cursor().copy(f"COPY {table} ({','.join(cols)}) FROM STDIN") as copy:
            for row in rows:
                copy.write_row([row[k] for k in cols])

accounts={}
sessions={}
def issue(user):
    token=secrets.token_urlsafe(40)
    sessions[token]=(user,time.time()+3600)
    return Result(user=user,session=Result(access_token=token,refresh_token=secrets.token_urlsafe(),expires_in=3600))

def identity(token):
    user,expiry=sessions.get(token,(None,0))
    if expiry<=time.time():
        raise HTTPException(401,"Login required")
    return user

def password_key(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)

class Local:
    def __init__(self,token=None):
        self.auth=self.admin=self
        self.token=token

    def create_user(self,data):
        email=data['email'].lower()
        if email in accounts: raise HTTPException(409,"Account exists")
        user=Result(id=uuid4(),email=email,user_metadata=data.get('user_metadata',{}))
        salt=secrets.token_bytes(16)
        with connect() as db:
            db.execute("INSERT INTO auth.users VALUES (%s,%s,%s)",(user.id,email,Jsonb(user.user_metadata)))
        accounts[email]=(salt,password_key(data['password'],salt),user)
        return Result(user=user)

    def sign_up(self,data):
        return issue(self.create_user(dict(data,user_metadata=data['options']['data'])).user)

    def sign_in_with_password(self,data):
        record=accounts.get(data['email'].lower())
        if not record or not hmac.compare_digest(record[1],password_key(data['password'],record[0])):
            raise HTTPException(401,"Invalid credentials")
        return issue(record[2])

    def get_user(self,token): return Result(user=identity(token))
    def sign_out(self,token,scope): sessions.pop(token,None)
    def refresh_session(self,token): raise HTTPException(401,"Sign in again in local demo")
    def delete_user(self,uid):
        with connect() as db: db.execute("DELETE FROM auth.users WHERE id=%s",(uid,))

    def rpc(self,name,args):
        assert name in ('get_cart_snapshot','mutate_cart','preview_order','place_order','order_progress','swap_dish','list_my_orders','food_group','frequent_dishes')
        def run():
            with connect() as db:
                try:
                    params=','.join(f'{key} => %s' for key in args)
                    return Result(data=db.execute(f"SELECT public.{name}({params}) AS value",tuple(args.values())).fetchone()['value'])
                except psycopg.Error as err:
                    raise APIError(dict(code=err.sqlstate,message=err.diag.message_primary,details=None,hint=None)) from err
        return Result(execute=run)

    def table(self,name): return Query(name,self.token)

class Query:
    """Minimal PostgREST subset. Only service code supplies names and columns."""
    def __init__(self,name,token):
        assert name in ('restaurants','dishes','profiles')
        self.name,self.token=name,token
        self.fields='*'
        self.filters=[]
        self.values=[]
        self.changes={}
    def select(self,fields): self.fields=fields; return self
    def limit(self,n): return self
    def eq(self,key,val): self.filters.append(key+'=%s');self.values.append(val);return self
    def lte(self,key,val): self.filters.append(key+'<=%s');self.values.append(val);return self
    def in_(self,key,val): self.filters.append(key+'=ANY(%s)');self.values.append(val);return self
    def update(self,data): self.changes=data;return self
    def execute(self):
        with connect() as db,db.transaction():
            if self.token:
                db.execute("SELECT set_config('app.uid', %s, true)",(str(identity(self.token).id),))
                db.execute("SET LOCAL ROLE authenticated")
            where=' AND '.join(self.filters) or 'true'
            query=f"SELECT {self.fields} FROM {self.name} WHERE {where}"
            if self.changes:
                updates=','.join(k+'=%s' for k in self.changes)
                query=f"UPDATE {self.name} SET {updates} WHERE {where} RETURNING *"
            return Result(data=db.execute(query,[*self.changes.values(),*self.values]).fetchall())
