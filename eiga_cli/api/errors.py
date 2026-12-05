class EigaError(Exception):
    """Base error for user-facing eiga-cli failures."""


class ScrapeError(EigaError):
    def __init__(self, url: str, reason: str):
        self.url = url
        super().__init__(f"Could not load {url}: {reason}")


class NoResultsError(EigaError):
    pass


class ExtensionError(EigaError):
    pass


class ManifestError(ExtensionError):
    pass


class ApiMismatchError(ExtensionError):
    pass


class SelectionCancelled(EigaError):
    pass
