"""過去分の収集（公開リポジトリ用）。取得したデータは日ごとに暗号化して bk/ に保存する。
平文は残さない。復号用の秘密鍵はこのリポジトリには無い。"""
import io, json, os, shutil, subprocess, tarfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
LIMIT = 5.5 * 3600
START = time.time()
TMP = "/tmp/bk_raw"


def sh(*a, inp=None):
    return subprocess.run(a, input=inp, capture_output=True, check=True).stdout


def done_list():
    p = "bk/_done.json"
    return set(json.load(open(p))) if os.path.exists(p) else set()


def push(date):
    for i in range(6):
        try:
            subprocess.run(["git", "rebase", "--abort"], capture_output=True)
            sh("git", "fetch", "-q", "origin", "main")
            sh("git", "reset", "-q", "--mixed", "origin/main")
            # 他の実行で _done.json が進んでいたら合わせる
            remote = set(json.loads(sh("git", "show", "origin/main:bk/_done.json") or b"[]")) if subprocess.run(["git", "cat-file", "-e", "origin/main:bk/_done.json"]).returncode == 0 else set()
            os.makedirs("bk", exist_ok=True)
            json.dump(sorted(remote | done_list() | {date}), open("bk/_done.json", "w"))
            sh("git", "add", "bk")
            if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
                return True
            sh("git", "commit", "-q", "-m", f"bk {date}")
            sh("git", "push", "-q", "origin", "HEAD:main")
            return True
        except subprocess.CalledProcessError as e:
            print("push retry", i, e.stderr[-300:] if e.stderr else "", flush=True)
            time.sleep(5 + i * 5)
    return False


def store(date):
    src = os.path.join(TMP, date)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:   # 中身は gzip 済みなので無圧縮でまとめる
        tf.add(src, arcname=date)
    key = os.urandom(32).hex().encode()
    open("/tmp/bk_k", "wb").write(key)
    enc = sh("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "file:/tmp/bk_k", inp=buf.getvalue())
    ek = sh("openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", "keys/public.pem", "-pkeyopt", "rsa_padding_mode:oaep", inp=key)
    os.remove("/tmp/bk_k")
    os.makedirs("bk", exist_ok=True)
    open(f"bk/{date}.key", "wb").write(ek)
    open(f"bk/{date}.bin", "wb").write(enc)
    shutil.rmtree(src, ignore_errors=True)


def main():
    dates = json.load(open("backfill/dates.json"))["dates"]
    os.makedirs(TMP, exist_ok=True)
    req = "/tmp/bk_request.json"
    for d in dates:
        if time.time() - START > LIMIT:
            print("時間切れ。続きは次の実行で", flush=True)
            break
        subprocess.run(["git", "fetch", "-q", "origin", "main"], capture_output=True)
        r = subprocess.run(["git", "show", "origin/main:bk/_done.json"], capture_output=True)
        done = set(json.loads(r.stdout)) if r.returncode == 0 else set()
        if d in done:
            continue
        json.dump({"dates": [d], "out": TMP}, open(req, "w"))
        env = dict(os.environ, REQUEST_FILE=req, ODDS_SEL="1,7,8", ONLY_DATE=d)
        subprocess.run(["python3", "backfill/collect.py"], env=env, check=False)
        summ = os.path.join(TMP, d, "summary.json")
        if os.path.exists(summ):
            store(d)
            push(d)
            print("保存", d, flush=True)
        else:
            # 開催なし（レース一覧が空）の日は完了扱い。取得失敗はやり直す
            chk = os.path.join(TMP, "_checked.json")
            if os.path.exists(chk) and d in json.load(open(chk)):
                push(d)
                print("開催なし", d, flush=True)
            else:
                print("取得失敗（次回やり直し）", d, flush=True)
    left = [d for d in dates if d not in done_list()]
    print("残り", len(left), flush=True)
    return len(left)


if __name__ == "__main__":
    left = main()
    if left and os.environ.get("GH_TOKEN"):
        subprocess.run(["gh", "workflow", "run", "backfill.yml"], check=False)
