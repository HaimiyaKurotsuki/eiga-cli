# Maintainer: Haimiya <349125465+HaimiyaKurotsuki@users.noreply.github.com>
pkgname=eiga-cli
pkgver=0.8.2
pkgrel=1
pkgdesc="Source-neutral media resolver runtime with external extensions"
arch=('x86_64')
url="https://github.com/HaimiyaKurotsuki/eiga-cli"
license=('MIT')
depends=('glibc')
makedepends=('python' 'uv')
optdepends=('python-gobject: native player window on Linux'
            'webkit2gtk: native player window on Linux')
source=("$pkgname-$pkgver.tar.gz::https://github.com/HaimiyaKurotsuki/eiga-cli/archive/refs/tags/v$pkgver.tar.gz")
# Reset to SKIP on version bump; the release workflow pins the verified
# GitHub source archive hash for the new tag after publishing.
sha256sums=('3f333b239db27948012871fcdd21f38ea89cea5731db8f8060772e91f5d37fc2')

build() {
    cd "$pkgname-$pkgver"
    uv venv
    source .venv/bin/activate

    # Install dependencies and dev dependencies (including pyinstaller)
    uv pip install .
    uv pip install pyinstaller

    # Build the one-file eiga-cli + eiga-player binary
    pyinstaller --clean --noconfirm eiga-cli.spec
}

package() {
    cd "$pkgname-$pkgver"

    # Install the compiled binary into the system bin directory
    install -Dm755 "dist/$pkgname" "$pkgdir/usr/bin/$pkgname"

    # Mark as externally managed so `eiga-cli self update` refuses to mutate it.
    install -dm755 "$pkgdir/usr/share/eiga-cli"
    printf 'pacman\n' > "$pkgdir/usr/share/eiga-cli/managed-by"

    # Install the license and readme
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
}
