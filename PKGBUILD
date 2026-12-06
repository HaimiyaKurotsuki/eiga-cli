# Maintainer: Haimiya <349125465+HaimiyaKurotsuki@users.noreply.github.com>
pkgname=eiga-cli-bin
pkgver=0.8.6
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
sha256sums=('82bac1d49eae0437fd73cfdadc0f24e29b6fd76efacea6dad6a0cf40da24f9b1')
sha256sums_x86_64=('0029eccbe017a5d1cbe56eeb982f8ac8bca024a7fcd122089921a531ee013e4e')
sha256sums_aarch64=('fcde987e585cb7244af273c3b916472c8a06f2d0beb1d43ef3de421f14805600')

package() {
    install -Dm755 "${srcdir}/${pkgname}-${pkgver}-${CARCH}" "${pkgdir}/usr/bin/${pkgname%-bin}"

    # Mark as externally managed so `eiga-cli self update` refuses to mutate it.
    install -dm755 "${pkgdir}/usr/share/${pkgname%-bin}"
    printf 'pacman\n' > "${pkgdir}/usr/share/${pkgname%-bin}/managed-by"

    cd "${srcdir}/${pkgname%-bin}-${pkgver}"
    install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
    install -Dm644 README.md "${pkgdir}/usr/share/doc/${pkgname}/README.md"
}
