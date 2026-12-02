"""Terminal entry point: report the actual command result to the GUI atomically."""
from __future__ import annotations
import json
from pathlib import Path
import sys
import traceback
from .engine import atomic
from .__main__ import main as cli_main


def execute(result_path, args, command=cli_main):
    code=1
    try:
        code=int(command(args) or 0)
    except KeyboardInterrupt:
        code=130
        print('\nCancelled. Check the saved transaction if needed.',file=sys.stderr)
    except BaseException:
        traceback.print_exc()
    finally:
        atomic(Path(result_path),json.dumps({'exit_code':code}).encode())
    return code


if __name__=='__main__':
    if len(sys.argv)<3:raise SystemExit('Missing result path or command.')
    raise SystemExit(execute(sys.argv[1],sys.argv[2:]))
