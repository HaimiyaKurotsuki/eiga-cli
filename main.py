"""eiga-cli entry point, including the installed console-script command."""

import sys

from eiga_cli.app import main


if __name__ == "__main__":
    sys.exit(main())
