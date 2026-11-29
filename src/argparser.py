import argparse

from src.version import EMBEDDED_PLAYER_VERSION


class ArgParse:
    def __init__(self):
        parser = argparse.ArgumentParser(
            prog="eiga-cli",
            description="Browse, stream and download Tamil, English and YTSRS movies and series."
        )

        parser.add_argument(
            "--player-version",
            action="version",
            version=f"eiga-player {EMBEDDED_PLAYER_VERSION}",
            help="Show the version of the embedded eiga-player"
        )

        # provider selection
        parser.add_argument(
            "--tamil",
            action="store_true",
            help="Use the Tamil source (moviesda; both sources with --dubbed)"
        )

        parser.add_argument(
            "--english",
            action="store_true",
            help="Use the isaidub English movie catalogue (requires --search)"
        )

        parser.add_argument(
            "--yts",
            action="store_true",
            help="Use the YTSRS movie and series magnet catalogue (requires --search)"
        )

        parser.add_argument(
            "--dubbed",
            action="store_true",
            help="Search both moviesda and isaidub dubbed catalogues (requires --search)"
        )

        parser.add_argument(
            "--latest",
            action="store_true",
            help="Show latest moviesda releases"
        )

        # search
        parser.add_argument(
            "-s", "--search",
            nargs="+",
            metavar="MOVIE",
            help="Search movie"
        )

        # year
        parser.add_argument(
            "-y", "--year",
            type=str,
            metavar="YEAR",
            help="Movie year"
        )

        # play/download
        group = parser.add_mutually_exclusive_group()

        group.add_argument(
            "-p", "--play",
            action="store_true",
            help="Stream movie"
        )

        group.add_argument(
            "-d", "--download",
            action="store_true",
            help="Download movie (default)"
        )

        self.parser = parser

    def parse(self):
        args = self.parser.parse_args()
        if not args.tamil and not args.english and not args.yts:
            self.parser.error("Choose a source with --tamil, --english or --yts (add --dubbed with --tamil for isaidub).")
        if args.yts and args.tamil:
            self.parser.error("--yts cannot be combined with --tamil.")
        if args.yts and args.english:
            self.parser.error("--yts cannot be combined with --english.")
        if args.yts and args.dubbed:
            self.parser.error("--yts cannot be combined with --dubbed.")
        if args.yts and args.latest:
            self.parser.error("--yts --latest is not supported yet.")
        if args.english and args.tamil:
            self.parser.error("--english cannot be combined with --tamil.")
        if args.english and args.dubbed:
            self.parser.error("--english cannot be combined with --dubbed.")
        if args.english and args.latest:
            self.parser.error("--english --latest is not supported yet.")
        if args.dubbed and args.latest:
            self.parser.error("--tamil --dubbed --latest is not supported yet.")
        if args.latest and (args.search or args.year):
            self.parser.error("--latest cannot be combined with --search or --year.")
        if args.year and not args.search:
            self.parser.error("--year requires --search.")
        if args.english and not args.search:
            self.parser.error("--english requires --search.")
        if args.dubbed and not args.search:
            self.parser.error("--dubbed requires --search.")
        if args.yts and not args.search:
            self.parser.error("--yts requires --search.")
        if not args.search and not args.latest:
            self.parser.error("Enter --tamil/--english/--yts --search MOVIE or --tamil --latest.")

        self.query = " ".join(args.search) if args.search else None
        self.year = args.year
        self.latest = args.latest
        self.tamil = args.tamil
        self.dubbed = args.dubbed
        self.english = args.english
        self.yts = args.yts

        # Download is the default
        self.download = not args.play

        return self
