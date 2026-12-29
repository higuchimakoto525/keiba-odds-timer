"""地方（NAR）1レースだけ、発走前の決まった時刻にオッズを記録する（東京大賞典 2026-12-29、ユーザー承認）。
保存は timer.py と同じく暗号化。単勝（API）、単複・3連複・3連単（人気順50件）のページ、確定後の結果ページ。"""
import sys, time, datetime as dt
from timer import fetch, store, now, JST
rid = sys.argv[1] if len(sys.argv) > 1 else "202644122909"
date = "20261229"
POST = dt.datetime(2026, 12, 29, 15, 40, tzinfo=JST)
LAB = [("m60", -60), ("m30", -30), ("m20", -20), ("m15", -15), ("m10", -10), ("m7", -7), ("m5", -5), ("m3", -3), ("m2", -2), ("final", 15)]
ref = f"https://nar.netkeiba.com/odds/index.html?race_id={rid}"
def snap(label):
    files = {"meta.txt": f"{rid} {label} fetched={now().isoformat()}".encode()}
    s, b = fetch(f"https://nar.netkeiba.com/api/api_get_nar_odds.html?pid=api_get_nar_odds&input=UTF-8&output=json&race_id={rid}&type=1&action=update&sort=odds&compress=0&_={int(time.time()*1000)}", ref)
    files["tansho.json"] = b
    for q in ("type=b1", "type=b8&housiki=c99", "type=b7&housiki=c99"):
        s2, b2 = fetch(f"https://nar.netkeiba.com/odds/index.html?{q}&race_id={rid}", ref)
        files[q.replace("&", "_").replace("=", "") + ".html"] = b2
    if label == "final":
        s3, b3 = fetch(f"https://nar.netkeiba.com/race/result.html?race_id={rid}", ref); files["result.html"] = b3
    store(date, rid, label, files); print(label, "stored", s, len(b), flush=True)
for label, off in LAB:
    t = POST + dt.timedelta(minutes=off)
    wait = (t - now()).total_seconds()
    if wait < -180: print(label, "skip (past)", flush=True); continue
    if wait > 0: time.sleep(wait)
    snap(label)
# 結果ページが未確定のときのため、+30分にもう一度
time.sleep(max(0, (POST + dt.timedelta(minutes=30) - now()).total_seconds())); snap("final")
