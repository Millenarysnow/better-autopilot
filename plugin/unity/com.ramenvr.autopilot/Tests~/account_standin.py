"""A minimal agent service for verifying Unity's local account-frame parsing.

    python plugin/unity/com.ramenvr.autopilot/Tests~/account_standin.py --unity <Unity.exe> --project <project>
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading

from websockets.sync.server import serve


def handler(ws):
    for text in ws:
        frame = json.loads(text)
        if frame.get("type") == "hello":
            ws.send(json.dumps({"type": "welcome", "role": "service", "session": "s1", "features": ["account"]}))
            ws.send(json.dumps({"type": "account", "mode": "own_keys", "coding_agent": "codex",
                                "llm_provider": "openai", "jev": {"configured": True, "provider": "custom-jev",
                                "base_url": "https://jev.test/v1", "model": "jev-model", "api_key": "••••1234"}}))
        elif frame.get("type") == "account":
            ws.send(json.dumps({"type": "account", "mode": "own_keys", "coding_agent": "codex",
                                "llm_provider": "openai", "jev": {"configured": True, "provider": "custom-jev",
                                "base_url": "https://jev.test/v1", "model": "jev-model", "api_key": "••••1234"}}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--unity", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--results", default=os.path.join(tempfile.gettempdir(), "autopilot-account-live.xml"))
    args = parser.parse_args()
    server = serve(handler, "127.0.0.1", 0)
    port = server.socket.getsockname()[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = dict(os.environ, RG_STANDIN_URL=f"ws://127.0.0.1:{port}/v1/bridge")
    log = args.results.replace(".xml", ".log")
    code = subprocess.call([args.unity, "-batchmode", "-nographics", "-projectPath", args.project, "-runTests",
                            "-testPlatform", "EditMode", "-testFilter", "Autopilot.Playtest.Tests.AccountLiveTests",
                            "-testResults", args.results, "-logFile", log], env=env)
    server.shutdown()
    text = open(args.results, encoding="utf-8").read() if os.path.exists(args.results) else ""
    match = re.search(r'<test-run [^>]*total="(\d+)" passed="(\d+)" failed="(\d+)"', text)
    ok = code == 0 and match and match.group(1) == match.group(2) != "0"
    print("OK" if ok else "FAILED", "Unity exit", code, "results", match.groups() if match else None)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
