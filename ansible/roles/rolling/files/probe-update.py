#!/usr/bin/env python3
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading
import time
from urllib.request import Request, urlopen
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--git-url", required=True)
    parser.add_argument("--repo", required=True, help="owner/repository")
    parser.add_argument("--issue", required=True, type=int)
    parser.add_argument("--ca", required=True, help="Public Forgejo TLS certificate")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--url", default="https://192.168.56.20")
    parser.add_argument("--s3", default="http://127.0.0.1:19000")
    parser.add_argument("ansible_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    token = os.environ.get("BDZ_FORGEJO_TOKEN")
    if not token:
        parser.error("Set BDZ_FORGEJO_TOKEN for the dedicated demo repository.")
    context = ssl.create_default_context(cafile=args.ca)
    stopped = threading.Event()
    lock = threading.Lock()
    failures = 0

    def request(path, method="GET", body=None, authenticated=False):
        headers = {"Content-Type": "application/json"} if body else {}
        if authenticated:
            headers["Authorization"] = f"token {token}"
        data = json.dumps(body).encode() if body else None
        req = Request(args.url.rstrip("/") + path, data=data, method=method, headers=headers)
        with urlopen(req, context=context, timeout=5) as response:
            return response.read()

    def command(argv):
        subprocess.run(argv, check=True, timeout=8, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0",
                                                     "AWS_MAX_ATTEMPTS": "1"})

    def forgejo_write():
        comments = f"/api/v1/repos/{args.repo}/issues"
        created = json.loads(request(f"{comments}/{args.issue}/comments", "POST",
                                     {"body": f"BDZ update probe {uuid4()}"}, True))
        request(f"{comments}/comments/{created['id']}", "DELETE", authenticated=True)

    def s3_write():
        key = f"bdz-probes/{uuid4()}"
        client = ["aws", "--endpoint-url", args.s3, "--region", "garage",
                  "--cli-connect-timeout", "3", "--cli-read-timeout", "3", "s3api"]
        target = ["--bucket", "forgejo", "--key", key]
        with tempfile.TemporaryDirectory() as work:
            source, copy = Path(work) / "source", Path(work) / "copy"
            payload = uuid4().bytes
            source.write_bytes(payload)
            command(client + ["put-object", *target, "--body", str(source)])
            try:
                command(client + ["get-object", *target, str(copy)])
                if copy.read_bytes() != payload:
                    raise ValueError("S3 payload mismatch")
            finally:
                command(client + ["delete-object", *target])

    with args.report.open("x", encoding="utf-8") as report:
        def log(name, started, error=None):
            nonlocal failures
            with lock:
                failures += error is not None
                entry = {"timestamp": datetime.now(timezone.utc).isoformat(),
                         "operation": name, "seconds": round(time.monotonic() - started, 3),
                         "ok": error is None, "error": error}
                print(json.dumps(entry), file=report, flush=True)

        def probe(name, action):
            started = time.monotonic()
            try:
                action()
            except Exception as exc:
                result = getattr(exc, "code", getattr(exc, "returncode", ""))
                log(name, started, f"{type(exc).__name__} {result}".strip())
            else:
                log(name, started)

        checks = [
            ("http", lambda: request("/api/healthz"), 0.25),
            ("git", lambda: command(["git", "ls-remote", "--exit-code", args.git_url, "HEAD"]), 2),
            ("forgejo_write", forgejo_write, 3),
            ("s3_write_read", s3_write, 3),
        ]
        for name, action, _ in checks:
            probe(name, action)
        if failures:
            print(f"Исходные проверки завершились с ошибками. Отчёт: {args.report}")
            return 1

        def loop(name, action, interval):
            while not stopped.is_set():
                probe(name, action)
                stopped.wait(interval)

        workers = [threading.Thread(target=loop, args=check) for check in checks]
        for worker in workers:
            worker.start()
        started = time.monotonic()
        result = 1
        try:
            ansible = ["ansible-playbook", "-i", "ansible/inventory.yml", "ansible/rolling-update.yml"]
            extra = args.ansible_args[1:] if args.ansible_args[:1] == ["--"] else args.ansible_args
            console_log = args.report.with_suffix(".ansible.log")
            with console_log.open("x", encoding="utf-8") as console:
                with subprocess.Popen(ansible + extra, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True,
                                      env={**os.environ, "PYTHONUNBUFFERED": "1"}) as play:
                    for line in play.stdout:
                        print(line, end="", flush=True)
                        now = datetime.now(timezone.utc).isoformat()
                        print(now, line, end="", file=console, flush=True)
                    result = play.wait()
        finally:
            stopped.set()
            for worker in workers:
                worker.join()
            log("rolling-update", started, f"exit {result}" if result else None)
        print(f"Ошибок: {failures}. Отчёт: {args.report}")
        return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
