# Maintainer: Haimiya <349125465+HaimiyaKurotsuki@users.noreply.github.com>
pkgname=eiga-cli-bin
pkgver=0.8.2
pkgrel=1
pkgdesc="Source-neutral media resolver runtime with external extensions"
arch=('x86_64' 'aarch64')
url="https://github.com/HaimiyaKurotsuki/eiga-cli"
license=('MIT')
depends=('glibc')
# PyInstaller one-file bundles: stripping can break the embedded payload.
options=('!strip')
provides=("${pkgname%-bin}")
conflicts=("${pkgname%-bin}")
source=("${pkgname%-bin}-${pkgver}.tar.gz::${url}/archive/refs/tags/v${pkgver}.tar.gz")
source_x86_64=("${pkgname}-${pkgver}-x86_64::${url}/releases/download/v${pkgver}/eiga-cli-${pkgver}-linux-x86_64")
source_aarch64=("${pkgname}-${pkgver}-aarch64::${url}/releases/download/v${pkgver}/eiga-cli-${pkgver}-linux-aarch64")
sha256sums=('3f333b239db27948012871fcdd21f38ea89cea5731db8f8060772e91f5d37fc2')
sha256sums_x86_64=('0d8a7e61ded8638f8db30ea7d40580b33d7806dd2bb396a1b2a2971abbb36430')
sha256sums_aarch64=('f34b30ab29b60848ea4cfd88ace831fe09a3d55d2bd5d56d2663afb98533a17f')

package() {
    install -Dm755 "${srcdir}/${pkgname}-${pkgver}-${CARCH}" "${pkgdir}/usr/bin/${pkgname%-bin}"

    # Mark as externally managed so `eiga-cli self update` refuses to mutate it.
    install -dm755 "${pkgdir}/usr/share/${pkgname%-bin}"
    printf 'pacman\n' > "${pkgdir}/usr/share/${pkgname%-bin}/managed-by"

    cd "${srcdir}/${pkgname%-bin}-${pkgver}"
    install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
    install -Dm644 README.md "${pkgdir}/usr/share/doc/${pkgname}/README.md"
}
