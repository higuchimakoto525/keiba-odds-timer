"""
過去レースのデータ収集（私的な検証用）。
指定した開催日のレースごとに、次を取得して gzip で保存する。
  - 確定オッズ（単勝・馬連・ワイド・馬単・3連複・3連単）… netkeiba のオッズAPI
  - 結果ページ（着順・払戻）
  - 馬柱(5走)ページ
サーバーに負担をかけないよう、1リクエストごとに間隔をあける。
"""
import gzip
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
WAIT = float(os.environ.get("WAIT_SEC", "2.5"))
ODDS_TYPES = {"1": "tansho", "4": "umaren", "5": "wide", "6": "umatan", "7": "sanrenpuku", "8": "sanrentan"}
# 過去分の追加収集では、券種を絞って時間を節約する（例 ODDS_SEL=1,7）
if os.environ.get("ODDS_SEL"):
    ODDS_TYPES = {k: v for k, v in ODDS_TYPES.items() if k in os.environ["ODDS_SEL"].split(",")}
SKIP_OIKIRI = os.environ.get("SKIP_OIKIRI") == "1"


def fetch(url, referer="https://race.netkeiba.com/"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer,
                                               "Accept-Language": "ja,en;q=0.8"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
                time.sleep(WAIT)
                return r.status, body
        except urllib.error.HTTPError as e:
            time.sleep(WAIT * 2)
            if attempt == 2:
                return e.code, b""
        except Exception as e:  # noqa: BLE001
            time.sleep(WAIT * 2)
            if attempt == 2:
                return -1, str(e).encode()
    return -1, b""


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, "wb") as f:
        f.write(data)


def race_ids_for(date):
    st, body = fetch(f"https://race.netkeiba.com/top/race_list_sub.html?kaisai_date={date}")
    ids = sorted(set(re.findall(rb"race_id=(\d{12})", body)))
    return st, [i.decode() for i in ids]


def odds_url(race_id, t):
    return ("https://race.netkeiba.com/api/api_get_jra_odds.html?pid=api_get_jra_odds"
            f"&input=UTF-8&output=json&race_id={race_id}&type={t}&action=init&sort=odds&compress=0")


def main():
    req = json.load(open(os.environ.get("REQUEST_FILE", "request.json"), encoding="utf-8"))
    dates = req["dates"]
    if os.environ.get("ONLY_DATE"):
        dates = [os.environ["ONLY_DATE"]]
    out_root = req.get("out", "data/raw")
    checked_path = os.path.join(out_root, "_checked.json")
    checked = set(json.load(open(checked_path))) if os.path.exists(checked_path) else set()
    for date in dates:
        if date in checked:
            continue
        summary = {"date": date, "races": []}
        st, ids = race_ids_for(date)
        summary["race_list_status"] = st
        print(f"{date}: race_list status={st} races={len(ids)}", flush=True)
        if not ids:
            if st == 200:
                checked.add(date)
                os.makedirs(out_root, exist_ok=True)
                json.dump(sorted(checked), open(checked_path, "w"))
            continue
        if os.path.exists(os.path.join(out_root, date, "summary.json")):
            checked.add(date)
            json.dump(sorted(checked), open(checked_path, "w"))
            continue
        for rid in ids:
            info = {"race_id": rid}
            d = os.path.join(out_root, date, rid)
            for t, name in ODDS_TYPES.items():
                s, b = fetch(odds_url(rid, t), f"https://race.netkeiba.com/odds/index.html?race_id={rid}")
                save(os.path.join(d, f"odds_{name}.json.gz"), b)
                cnt = 0
                try:
                    j = json.loads(b.decode("utf-8"))
                    data = j.get("data") or {}
                    o = (data.get("odds") or {}).get(t) or {}
                    cnt = len(o)
                except Exception:  # noqa: BLE001
                    pass
                info[f"odds_{name}"] = [s, cnt]
            s, b = fetch(f"https://race.netkeiba.com/race/result.html?race_id={rid}")
            save(os.path.join(d, "result.html.gz"), b)
            info["result"] = [s, len(b)]
            s, b = fetch(f"https://race.netkeiba.com/race/shutuba_past.html?race_id={rid}")
            save(os.path.join(d, "shutuba_past.html.gz"), b)
            info["shutuba_past"] = [s, len(b)]
            if not SKIP_OIKIRI:
                s, b = fetch(f"https://race.netkeiba.com/race/oikiri.html?race_id={rid}")
                save(os.path.join(d, "oikiri.html.gz"), b)
                info["oikiri"] = [s, len(b)]
            summary["races"].append(info)
            print(json.dumps(info, ensure_ascii=False), flush=True)
        os.makedirs(os.path.join(out_root, date), exist_ok=True)
        with open(os.path.join(out_root, date, "summary.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=1)
        checked.add(date)
        json.dump(sorted(checked), open(checked_path, "w"))


if __name__ == "__main__":
    sys.exit(main())
