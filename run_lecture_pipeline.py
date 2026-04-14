import sys

from lecture_agents.cli import main


if __name__ == "__main__":
    argv = sys.argv[1:]
    if not argv or argv[0] != "run":
        argv = ["run", *argv]
    raise SystemExit(main(argv))
