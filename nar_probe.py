"""地方（NAR）1レース分の取得が可能かを確かめる（私的な検証用、ユーザー承認 2026-12-29 東京大賞典のみ）。結果は暗号化して保存する。"""
import sys, time
from timer import fetch, store
date = "20261229"
NREF = "https://nar.netkeiba.com/"
files = {}
s, b = fetch("https://nar.netkeiba.com/robots.txt", NREF); files["robots.txt"] = b; print("robots", s, len(b), flush=True)
s, b = fetch(f"https://nar.netkeiba.com/top/race_list_sub.html?kaisai_date={date}", NREF); files["race_list.html"] = b; print("race_list", s, len(b), flush=True)
rid = sys.argv[1] if len(sys.argv) > 1 else "202644122909"
s, b = fetch(f"https://nar.netkeiba.com/odds/index.html?race_id={rid}", NREF); files["odds_index.html"] = b; print("odds_index", s, len(b), flush=True)
for name in ("api_get_nar_odds", "api_get_jra_odds"):
    for t in ("1", "8"):
        u = (f"https://nar.netkeiba.com/api/{name}.html?pid={name}&input=UTF-8&output=json&race_id={rid}"
             f"&type={t}&action=update&sort=odds&compress=0&_={int(time.time()*1000)}")
        s, b = fetch(u, f"https://nar.netkeiba.com/odds/index.html?race_id={rid}")
        files[f"{name}_t{t}.json"] = b; print(name, t, s, len(b), flush=True)
s, b = fetch(f"https://nar.netkeiba.com/race/shutuba.html?race_id={rid}", NREF); files["shutuba.html"] = b; print("shutuba", s, len(b), flush=True)
store(date, rid, "narprobe", files)
