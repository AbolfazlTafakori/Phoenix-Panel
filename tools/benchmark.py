"""Run a loopback-only read benchmark against a fresh synthetic PostgreSQL schema."""
import json, os, platform, secrets, socket, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
import httpx
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet

base=Path(__file__).resolve().parents[1]
url=make_url(os.environ["PV_TEST_URL"])
schema="pv_bench_"+secrets.token_hex(8)
root=create_engine(url,hide_parameters=True)
with root.begin() as c:
    c.exec_driver_sql("CREATE SCHEMA "+schema)
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
# Use HTTPS origin for cookie policy, forwarded headers remain disabled. The benchmark supplies the local Host header.
origin="https://testserver"
env={**os.environ,"DATABASE_URL":url.update_query_dict({"options":"-csearch_path="+schema}).render_as_string(hide_password=False),"PV_ORIGIN":origin,
     "PV_KEY":Fernet.generate_key().decode(),"PV_TOTP":"","PV_OWNER_ID":"","PV_BOT_NAME":"","PV_HOOK_SECRET":"","PV_ALLOW_SEND":"no"}
env.pop("PV_DB",None)
os.environ.update(env)
sys.path.insert(0,str(base/"backend"))
command.upgrade(Config(str(base/"backend/alembic.ini")),"head")
import access as gate
from database import engine
pw=secrets.token_urlsafe(24)
with gate.conn(True) as c:
    gate.create(c,gate.Signup(username="owner",fullName="مالک آزمایشی",password=pw),"",gate.hasher.hash(pw),True)
    c.execute("""INSERT INTO member(id,username,fullName,phone,handle,salt,password,role,status,registered)
         SELECT 'id-'||i,'user-'||i,'عضو '||i,'','','','disabled','user','pending',1700000000+i
         FROM generate_series(1,510) AS i""")
headers={"host":"testserver","origin":origin,"x-pv":"1"}
host=f"http://127.0.0.1:{port}"
process_info=tempfile.TemporaryDirectory()
pid_file=Path(process_info.name)/"pid"
entry="import os,sys,uvicorn;from pathlib import Path;Path(sys.argv[1]).write_text(str(os.getpid()));uvicorn.run('access:app',host='127.0.0.1',port=int(sys.argv[2]),access_log=False,proxy_headers=False)"
server=subprocess.Popen([sys.executable,"-c",entry,str(pid_file),str(port)],cwd=base/"backend",env=env)
def usage():
    pid=int(pid_file.read_text())
    if os.name=="nt":
        ps=f"Get-Process -Id {pid} | Select-Object CPU,WorkingSet64 | ConvertTo-Json -Compress"
        d=json.loads(subprocess.check_output(["powershell","-NoProfile","-Command",ps]))
        return d["CPU"],d["WorkingSet64"]
    stat=Path(f"/proc/{pid}/stat").read_text().split(") ",1)[1].split()
    return (int(stat[11])+int(stat[12]))/os.sysconf("SC_CLK_TCK"),int(stat[21])*os.sysconf("SC_PAGE_SIZE")
try:
    with httpx.Client(base_url=host,headers=headers,trust_env=False,timeout=10) as client:
        for i in range(100):
            try:
                if client.get("/health").status_code==200: break
            except httpx.ConnectError: pass
            time.sleep(.1)
        login=client.post("/account/login",json={"username":"owner","password":pw})
        login.raise_for_status()
        headers["cookie"]=f"{gate.COOKIE}={login.cookies[gate.COOKIE]}"
        def read(i):
            t=time.perf_counter()
            r=client.get("/api/v1/admin/people",params={"page":1+i%21},headers=headers)
            r.raise_for_status()
            assert r.json()["total"]==510
            return (time.perf_counter()-t)*1000
        for i in range(8):read(i)
        cpu0,_=usage()
        start=time.perf_counter()
        with ThreadPoolExecutor(4) as pool:
            elapsed=sorted(pool.map(read,range(120)))
        wall=time.perf_counter()-start
        cpu1,rss=usage()
        print(json.dumps({"platform":platform.platform(),"logical_cpus":os.cpu_count(),"rows":510,"route":"/api/v1/admin/people",
            "threads":4,"requests":120,"seconds":round(wall,3),"p50_ms":round(statistics.median(elapsed),2),
            "p95_ms":round(elapsed[113],2),"web_cpu_seconds":round(cpu1-cpu0,3),"web_rss_mib_end":round(rss/1024**2,1)},indent=2))
finally:
    if os.name=="nt" and pid_file.exists():
        subprocess.run(["taskkill","/PID",str(int(pid_file.read_text())),"/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    else:
        server.terminate()
    server.wait(timeout=15)
    engine.dispose()
    with root.begin() as c:
        c.exec_driver_sql("DROP SCHEMA "+schema+" CASCADE")
    root.dispose()
    process_info.cleanup()
