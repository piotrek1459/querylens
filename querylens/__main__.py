"""Run the local coursework application: python3 -m querylens."""

import argparse
import os

from .server import make_server
from .service import Application, DEFAULT_DATABASE


def main():
    parser = argparse.ArgumentParser(description="QueryLens local AI analytics demo")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mode", choices=("recorded", "ollama"), default=os.getenv("QUERYLENS_MODE", "recorded"))
    parser.add_argument("--database", default=str(DEFAULT_DATABASE))
    args = parser.parse_args()
    app = Application(args.database, mode=args.mode, base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
                      model=os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b"))
    server = make_server(app, args.port)
    print(f"QueryLens: http://127.0.0.1:{server.server_port}", flush=True)
    print(f"Mode: {args.mode}" + (" (recorded plans; no AI inference)" if args.mode == "recorded" else f" ({app.model})"), flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
