"""
開催日に、各レースの発走15分前・5分前・2分前と確定後（+12分）に
単勝・複勝・3連複・3連単オッズを取得して保存する（私的な検証用）。
保存データは公開鍵で暗号化してから置く（中身は秘密鍵がないと読めない）。
"""
import datetime as dt, gzip, io, json, os, re, subprocess, sys, tarfile, time, urllib.request, urllib.error

JST = dt.timezone(dt.timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
TYPES = {"1": "tansho", "2": "fukusho", "4": "umaren", "5": "wide", "6": "umatan", "7": "sanrenpuku", "8": "sanrentan"}
LABELS = [("m60", -60), ("m30", -30), ("m20", -20), ("m15", -15), ("m10", -10), ("m7", -7), ("m5", -5), ("m3", -3), ("m2", -2), ("final", 12)]
LIGHT = {"m20", "m10", "m7", "m3"}   # 単勝・複勝だけの軽い記録
LATE_OK = 3 * 60            # 予定時刻から3分以内なら取得する
RUN_LIMIT = 5 * 3600 + 30 * 60  # 1回の実行の上限（GitHubは6時間まで）
START = time.time()


def now():
    return dt.datetime.now(JST)


def fetch(url, ref="https://race.netkeiba.com/"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref, "Accept-Language": "ja,en;q=0.8"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                b = r.read(); time.sleep(1.0); return r.status, b
        except urllib.error.HTTPError as e:
            if i == 2: return e.code, b""
        except Exception:
            if i == 2: return 0, b""
        time.sleep(2)


def odds_url(rid, t):
    return ("https://race.netkeiba.com/api/api_get_jra_odds.html?pid=api_get_jra_odds"
            f"&input=UTF-8&output=json&race_id={rid}&type={t}&action=update&sort=odds&compress=0&_={int(time.time()*1000)}")


def race_list(date):
    st, body = fetch(f"https://race.netkeiba.com/top/race_list_sub.html?kaisai_date={date}")
    html = body.decode("utf-8", "ignore"); out, seen = [], set()
    for chunk in html.split("RaceList_DataItem")[1:]:
        m = re.search(r"race_id=(\d{12})", chunk); t = re.search(r"(\d{1,2}):(\d{2})", chunk)
        if m and t and m.group(1) not in seen:
            seen.add(m.group(1)); out.append((m.group(1), int(t.group(1)), int(t.group(2))))
    print(f"race_list status={st} races={len(out)}", flush=True)
    return out


def sh(*a, inp=None):
    return subprocess.run(a, input=inp, capture_output=True, check=True).stdout


def store(date, rid, label, files):
    """files: {name: bytes} を tar.gz にまとめ、AES鍵で暗号化、AES鍵は公開鍵で暗号化"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for n, b in files.items():
            ti = tarfile.TarInfo(n); ti.size = len(b); tf.addfile(ti, io.BytesIO(b))
    key = os.urandom(32).hex().encode()
    open("/tmp/k", "wb").write(key)
    enc = sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "file:/tmp/k", inp=buf.getvalue())
    ek = sh("openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", "keys/public.pem", "-pkeyopt", "rsa_padding_mode:oaep", inp=key)
    os.remove("/tmp/k")
    d = f"data/{date}"; os.makedirs(d, exist_ok=True)
    open(f"{d}/{rid}_{label}.key", "wb").write(ek)
    open(f"{d}/{rid}_{label}.bin", "wb").write(enc)
    for i in range(6):
        try:
            subprocess.run(["git", "rebase", "--abort"], capture_output=True)
            sh("git", "fetch", "-q", "origin", "main")
            sh("git", "reset", "-q", "--mixed", "origin/main")   # 作業ファイルは残したまま最新に合わせる
            sh("git", "add", "data")
            if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0: return
            sh("git", "commit", "-q", "-m", f"{rid} {label}")
            sh("git", "push", "-q", "origin", "HEAD:main"); return
        except subprocess.CalledProcessError as e:
            print("push retry", (e.stderr or b"")[-200:], flush=True); time.sleep(3)


def main():
    date = os.environ.get("DATE") or now().strftime("%Y%m%d")
    races = race_list(date)
    if not races: return
    jobs = []
    for rid, h, m in races:
        post = dt.datetime.strptime(date, "%Y%m%d").replace(hour=h, minute=m, tzinfo=JST)
        for label, off in LABELS:
            jobs.append((post + dt.timedelta(minutes=off), rid, label))
    jobs.sort()
    for at, rid, label in jobs:
        if os.path.exists(f"data/{date}/{rid}_{label}.bin"): continue
        wait = (at - now()).total_seconds()
        if wait < -LATE_OK:
            print(f"miss {rid} {label} late={-wait:.0f}s", flush=True); continue
        if time.time() + max(wait, 0) - START > RUN_LIMIT:
            print("time limit -> next run", flush=True)
            subprocess.run(["gh", "workflow", "run", "timer.yml", "-f", f"date={date}"]); return
        if wait > 0: time.sleep(wait)
        t0 = now(); files = {}
        ref = f"https://race.netkeiba.com/odds/index.html?race_id={rid}"
        for t, name in TYPES.items():
            if label in LIGHT and t not in ("1", "2"): continue
            s, b = fetch(odds_url(rid, t), ref); files[f"{name}.json"] = b
        if label == "final":
            s, b = fetch(f"https://race.netkeiba.com/race/result.html?race_id={rid}"); files["result.html"] = b
        try: odt = (json.loads(files["tansho.json"] or b"{}").get("data") or {}).get("official_datetime", "")
        except Exception: odt = ""
        files["meta.json"] = json.dumps({"rid": rid, "label": label, "planned": at.isoformat(), "fetched": t0.isoformat(), "official": odt,
                                         "sizes": {k: len(v) for k, v in files.items()}}).encode()
        store(date, rid, label, files)
        print(f"ok {rid} {label} planned={at:%H:%M} fetched={t0:%H:%M:%S} official={odt}", flush=True)
    print("all done", flush=True)


if __name__ == "__main__":
    main()
