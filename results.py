"""
確定後の着順を取り直す（私的な検証用）。
final（発走+12分）の時点では着順が上位5頭だけのことがあるため、
発走から20分以上たったレースの結果ページを取り直して {race_id}_res として暗号化保存する。
"""
import datetime as dt, os, timer

def main():
    date = os.environ.get("DATE") or timer.now().strftime("%Y%m%d")
    for rid, h, m in timer.race_list(date):
        post = dt.datetime.strptime(date, "%Y%m%d").replace(hour=h, minute=m, tzinfo=timer.JST)
        if timer.now() < post + dt.timedelta(minutes=20): continue
        if os.path.exists(f"data/{date}/{rid}_res.bin"): continue
        s, b = timer.fetch(f"https://race.netkeiba.com/race/result.html?race_id={rid}")
        if s != 200 or len(b) < 2000: print("skip", rid, s, len(b), flush=True); continue
        t0 = timer.now()
        files = {"result.html": b, "meta.json": (
            '{"rid": "%s", "label": "res", "fetched": "%s"}' % (rid, t0.isoformat())).encode()}
        timer.store(date, rid, "res", files)
        print("ok", rid, "res", f"{t0:%H:%M:%S}", flush=True)

if __name__ == "__main__":
    main()
