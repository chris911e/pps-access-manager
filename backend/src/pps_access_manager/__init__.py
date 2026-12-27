import argparse


def main() -> None:
    import uvicorn

    from .logs import configure_logging

    parser = argparse.ArgumentParser(description="Run the PPS Access Manager.")
    parser.add_argument("--reload", action="store_true", help="restart when the code changes")
    parser.add_argument("--host", help="default: 0.0.0.0, or 127.0.0.1 with --reload")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    host = args.host or ("127.0.0.1" if args.reload else "0.0.0.0")
    configure_logging()
    uvicorn.run(
        "pps_access_manager.main:app",
        host=host,
        port=args.port,
        reload=args.reload,
        log_config=None,  # keep ours
    )
