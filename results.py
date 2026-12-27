"""
確定後の着順を取り直す（私的な検証用）。
final（発走+12分）の時点では着順が上位5頭だけのことがあるため、
発走から20分以上たったレースの結果ページを取り直して res/{date}/{race_id}.bin として暗号化保存する（data/ の外：timer の git add data で消されないため）。
"""
import datetime as dt, io, os, subprocess, tarfile, time, timer

def store_res(date, rid, files):
    """timer.store と同じ暗号化。保存先は res/{date}/（timer の git add data で消されないよう data/ の外）"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for n, b in files.items():
            ti = tarfile.TarInfo(n); ti.size = len(b); tf.addfile(ti, io.BytesIO(b))
    key = os.urandom(32).hex().encode()
    open("/tmp/k", "wb").write(key)
    enc = timer.sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "file:/tmp/k", inp=buf.getvalue())
    ek = timer.sh("openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", "keys/public.pem", "-pkeyopt", "rsa_padding_mode:oaep", inp=key)
    os.remove("/tmp/k")
    d = f"res/{date}"; os.makedirs(d, exist_ok=True)
    open(f"{d}/{rid}.key", "wb").write(ek); open(f"{d}/{rid}.bin", "wb").write(enc)
    for i in range(6):
        try:
            subprocess.run(["git", "rebase", "--abort"], capture_output=True)
            timer.sh("git", "fetch", "-q", "origin", "main")
            timer.sh("git", "reset", "-q", "--mixed", "origin/main")
            timer.sh("git", "add", "res")
            if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0: return
            timer.sh("git", "commit", "-q", "-m", f"{rid} res")
            timer.sh("git", "push", "-q", "origin", "HEAD:main"); return
        except subprocess.CalledProcessError as e:
            print("push retry", (e.stderr or b"")[-200:], flush=True); time.sleep(3)


def main():
    date = os.environ.get("DATE") or timer.now().strftime("%Y%m%d")
    for rid, h, m in timer.race_list(date):
        post = dt.datetime.strptime(date, "%Y%m%d").replace(hour=h, minute=m, tzinfo=timer.JST)
        if timer.now() < post + dt.timedelta(minutes=20): continue
        if os.path.exists(f"res/{date}/{rid}.bin"): continue
        s, b = timer.fetch(f"https://race.netkeiba.com/race/result.html?race_id={rid}")
        if s != 200 or len(b) < 2000: print("skip", rid, s, len(b), flush=True); continue
        # 確定前のページ（着順なし・払戻がぼかし）は保存しない。保存すると「ファイルあり」で二度と取り直さないため
        _t = b.decode("utf-8", "ignore")
        if _t.count("HorseList") < 4 or "Bokashi" in _t or " Blur" in _t:
            print("wait", rid, "not final yet", flush=True); continue
        t0 = timer.now()
        files = {"result.html": b, "meta.json": (
            '{"rid": "%s", "label": "res", "fetched": "%s"}' % (rid, t0.isoformat())).encode()}
        store_res(date, rid, files)
        print("ok", rid, "res", f"{t0:%H:%M:%S}", flush=True)

if __name__ == "__main__":
    main()
