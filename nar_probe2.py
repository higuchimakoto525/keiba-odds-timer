"""NAR 3連単の人気順ページの形を確かめる（東京大賞典のみ、ユーザー承認）。"""
import sys
from timer import fetch, store
rid = sys.argv[1] if len(sys.argv) > 1 else "202644122909"
ref = f"https://nar.netkeiba.com/odds/index.html?race_id={rid}"
files = {}
for q in ("type=b1", "type=b8", "type=b8&housiki=c99", "type=b8&housiki=c0", "type=b7&housiki=c99", "type=b5&housiki=c99"):
    s, b = fetch(f"https://nar.netkeiba.com/odds/index.html?{q}&race_id={rid}", ref)
    files[q.replace("&", "_").replace("=", "") + ".html"] = b; print(q, s, len(b), flush=True)
store("20261229", rid, "narprobe2", files)
