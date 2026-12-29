"""Gera as artes animadas do README em docs/readme.

    pip install pillow fonttools brotli
    npm --prefix frontend install        # traz a Manrope
    python design/readme/build.py

O GitHub mostra SVG dentro de <img>: sem scripts e sem arquivos externos. Por isso a fonte
(só as letras usadas) e as peças 3D vão embutidas em cada arquivo. Com prefers-reduced-motion,
cada arte para numa composição legível.
"""

import base64
import io
import re
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / "frontend/src/assets/stack"
FONT = ROOT / "frontend/node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2"
OUT = ROOT / "docs/readme"

# Mesmos valores de frontend/src/styles.css
GREEN, GREEN_2, GREEN_3 = "#10251e", "#17332a", "#21453a"
BEIGE, BEIGE_2, BEIGE_3 = "#ebe1cf", "#f7f1e6", "#d5cbb8"
ORANGE, ON_GREEN, MIST, SLATE = "#ff9f4a", "#f1eadc", "#a9b9ae", "#4b5850"
EASE = "cubic-bezier(.77,0,.175,1)"

# largura, altura, centro e subida de cada peça em cm: LAYERS de frontend/src/lib/media.ts
LAYERS = {
    "monitor": (76, 54, 9, 19),
    "notebook": (46, 28, 1, 2.4),
    "teclado": (46, 28, 1, 3),
    "smartphone": (20, 14, 0.5, 1.3),
    "headset": (30, 30, 8.4, 20),
}
ISO_UP = 0.8578


def font_face(svg: str) -> str:
    chars = set(re.sub(r"<style>.*?</style>|<[^>]+>", "", svg, flags=re.S)) | set(" &")
    font = TTFont(FONT)
    options = subset.Options()
    options.flavor = "woff2"
    tool = subset.Subsetter(options)
    tool.populate(unicodes=[ord(c) for c in chars])
    tool.subset(font)
    font.flavor = "woff2"
    buffer = io.BytesIO()
    font.save(buffer)
    data = base64.b64encode(buffer.getvalue()).decode()
    return f"@font-face{{font-family:M;font-weight:200 800;font-display:swap;src:url(data:font/woff2;base64,{data})}}"


def picture(name: str, width: float) -> str:
    """Peça em WebP embutida, no dobro da largura em que aparece."""
    image = Image.open(STACK / f"{name}.webp")
    size = min(image.width, round(width * 2))
    image = image.resize((size, round(image.height * size / image.width)), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=84, method=6)
    return "data:image/webp;base64," + base64.b64encode(buffer.getvalue()).decode()


def piece(name: str, x: float, y: float, scale: float, extra: str = "", file: str = "") -> str:
    """Centro do quadro em (x, y); scale em px por cm."""
    w, h = LAYERS[name][0] * scale, LAYERS[name][1] * scale
    return (
        f'<image {extra} x="{x - w / 2:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'href="{picture(file or name, w)}"/>'
    )


def text(x, y, value, size=26, weight=500, fill="currentColor", anchor="start", extra="") -> str:
    spacing = -0.045 if size >= 60 else -0.02
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}" letter-spacing="{size * spacing:.2f}" {extra}>{escape(value)}</text>'
    )


def save(name, width, height, title, background, color, body, css="", radius=18):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" color="{color}"><title>{escape(title)}</title><style>/*FONT*/'
        f"text{{font-family:M,Manrope,system-ui,sans-serif}}{css}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
        f'<clipPath id="c"><rect width="{width}" height="{height}" rx="{radius}"/></clipPath>'
        f'<g clip-path="url(#c)"><rect width="{width}" height="{height}" fill="{background}"/>{body}</g></svg>'
    )
    svg = svg.replace("/*FONT*/", font_face(svg))
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
    print(f"{name}.svg {len(svg) / 1024:.0f} KB")


def assembled(scale, base):
    """Centro vertical de cada peça com a pilha montada; base = y do pé do monitor."""
    z, out = 0.0, {}
    for name, (_, _, center, rise) in LAYERS.items():
        out[name] = base - (z + center) * ISO_UP * scale
        z += rise
    return out


def pile(x, base, scale, only=tuple(LAYERS)):
    at = assembled(scale, base)
    return "".join(
        piece(n, x, at[n], scale, file=f"{n}-contact" if n != "headset" else "") for n in LAYERS if n in only
    )


def hero():
    w, h, s, x = 1000, 860, 8.3, 500
    start = assembled(s, 735)
    # destino, lado, y do rótulo, ponto de partida do fio, padrão, frase
    opened = {
        "headset": (118, 1, 112, 612, "Facade", "um checkout, uma porta"),
        "smartphone": (292, -1, 292, 424, "Observer", "todo mundo fica sabendo"),
        "teclado": (400, 1, 392, 670, "Strategy", "troca a tecla, não o código"),
        "notebook": (522, -1, 512, 330, "Factory Method", "pede pelo nome, recebe pronto"),
        "monitor": (672, 1, 762, 615, "Singleton", "uma conexão sustenta tudo"),
    }
    css = f"""
.p{{animation:14s {EASE} infinite}}.t{{animation:tt 14s ease infinite}}.l{{opacity:0;animation:14s ease infinite}}
.k{{animation:kk 14s ease infinite}}
.z{{transform:scale(1.35);transform-origin:500px 800px;animation:zz 14s {EASE} infinite}}
@keyframes zz{{0%,13%{{transform:scale(1.35)}}25%,84%{{transform:none}}94%,100%{{transform:scale(1.35)}}}}
@keyframes tt{{0%,14%{{opacity:1}}19%,91%{{opacity:0}}97%,100%{{opacity:1}}}}
@keyframes kk{{0%,15%{{opacity:1}}22%,88%{{opacity:0}}93%,100%{{opacity:1}}}}"""
    body = '<g class="t">' + text(46, 150, "Cinco padrões,", 131, 700)
    body += text(46, 282, "uma", 131, 700) + text(954, 282, "loja.", 131, 700, anchor="end") + "</g>"
    body += '<g class="z">'
    labels = ""
    for i, name in enumerate(LAYERS):
        y, side, ly, reach, pattern, phrase = opened[name]
        d = y - start[name]
        css += (
            f"@keyframes p{i}{{0%,{13 + i * 0.4:.1f}%{{transform:none}}"
            f"{25 + i * 0.4:.1f}%,84%{{transform:translateY({d:.1f}px)}}94%,100%{{transform:none}}}}"
            f".p{i}{{animation-name:p{i}}}"
        )
        inner = piece(name, x, start[name], s)
        if name != "headset":
            inner += piece(name, x, start[name], s, 'class="k"', f"{name}-contact")
        body += f'<g class="p p{i}">{inner}</g>'
        order = 4 - i  # rótulos aparecem do topo para a base, na ordem em que o pedido passa
        t = 26 + order * 2.2
        css += (
            f"@keyframes l{i}{{0%,{t:.1f}%{{opacity:0}}{t + 4:.1f}%,81%{{opacity:1}}85%,100%{{opacity:0}}}}"
            f".l{i}{{animation-name:l{i}}}"
        )
        edge = 712 if side > 0 else 288
        tx = 726 if side > 0 else 40
        labels += (
            f'<g class="l l{i}"><path d="M{reach} {ly - 9}H{edge}" stroke="{MIST}" stroke-opacity=".5"/>'
            + text(tx, ly, pattern, 33, 650)
            + text(tx, ly + 31, phrase, 19, 500, MIST)
            + "</g>"
        )
    body += "</g>" + labels
    body += '<g class="t">' + text(46, 758, "Design Shop", 26, 700)
    body += text(46, 790, "Loja full stack", 22, 500, MIST) + text(46, 818, "em React e FastAPI", 22, 500, MIST) + "</g>"
    save("hero", w, h, "Cinco padrões, uma loja: a pilha de produtos se abre e mostra os cinco padrões de projeto", GREEN, ON_GREEN, body, css)


def buttons():
    for name, label, main in (
        ("loja", "Ver a loja", False),
        ("padroes", "Os padrões", False),
        ("api", "A API", False),
        ("rodar", "Rodar aqui", True),
    ):
        fill, color = (ORANGE, GREEN) if main else (GREEN_2, ON_GREEN)
        save(f"ir-{name}", 220, 60, label, fill, color, text(110, 38, label, 22, 650, anchor="middle"), radius=30)


def cycle(n, total, on=0.9):
    """keyframes para acender o item i de n, um por vez."""
    out = ""
    for i in range(n):
        a, b = 100 * i / n, 100 * (i + on) / n
        out += f"@keyframes o{i}{{0%{{opacity:{1 if i == 0 else 0}}}{max(a, .01):.2f}%{{opacity:0}}{a + 2.5:.2f}%,{b:.2f}%{{opacity:1}}{min(b + 2.5, 99.9):.2f}%,100%{{opacity:0}}}}"
        out += f".o{i}{{opacity:{1 if i == 0 else 0};animation:o{i} {total}s ease infinite}}"
    return out.replace("0%{opacity:1}0.01%", "0%")


def facade():
    steps = ["Confere o estoque", "Calcula frete e desconto", "Grava o pedido", "Cobra", "Avisa quem precisa saber"]
    css = cycle(5, 7.5, 1)
    body = piece("headset", 215, 205, 14)
    body += f'<rect x="352" y="172" width="196" height="66" rx="33" fill="{ORANGE}"/>'
    body += text(450, 214, "checkout()", 28, 700, GREEN, "middle")
    body += f'<path d="M548 205H622" stroke="{MIST}" stroke-opacity=".5" stroke-width="2"/>'
    body += f'<path d="M622 73V337" stroke="{MIST}" stroke-opacity=".5" stroke-width="2"/>'
    for i, step in enumerate(steps):
        y = 73 + i * 66
        body += f'<circle cx="622" cy="{y}" r="7" fill="{GREEN}" stroke="{MIST}" stroke-width="2"/>'
        body += text(650, y + 9, step, 26, 600, MIST)
        body += f'<g class="o{i}"><circle cx="622" cy="{y}" r="11" fill="{ORANGE}"/>' + text(650, y + 9, step, 26, 600, ON_GREEN) + "</g>"
    save("facade", 1000, 410, "checkout() conduz cinco etapas em ordem", GREEN, ON_GREEN, body, css)


def factory():
    rows = [("“pix”", "PixPayment"), ("“cartao”", "CreditCardPayment"), ("“boleto”", "BoletoPayment")]
    css = cycle(3, 7.5)
    body = piece("notebook", 470, 205, 9.6)
    paths = ""
    for i, (key, made) in enumerate(rows):
        y = 85 + i * 120
        line = f"M196 {y}C290 {y} 280 205 350 205M590 205C650 205 640 {y} 690 {y}"
        paths += f'<path d="{line}" fill="none" stroke="{SLATE}" stroke-opacity=".35" stroke-width="2"/>'
        paths += f'<path class="o{i}" d="{line}" fill="none" stroke="{GREEN}" stroke-width="4"/>'
        for g, op in (("", ".5"), (f'class="o{i}"', "1")):
            paths += f'<g {g} fill-opacity="{op}">' + text(50, y + 10, key, 30, 650) + text(704, y + 10, made, 28, 650) + "</g>"
    save("factory", 1000, 410, "O nome do método entra na PaymentFactory e sai a classe de pagamento certa", BEIGE, GREEN, paths + body, css)


def strategy():
    keys = [
        ("Cartão", "aprova na hora", "até R$ 12.000"),
        ("Pix", "gera o código", "e fica pendente"),
        ("Boleto", "gera a linha digitável", "e fica pendente"),
    ]
    css = cycle(3, 7.5) + "".join(
        f"@keyframes d{i}{{0%,{max(100 * i / 3 - 1, 0):.1f}%{{transform:none}}{100 * i / 3 + 2.5:.1f}%,{100 * i / 3 + 29:.1f}%{{transform:translateY(12px)}}"
        f"{100 * i / 3 + 32:.1f}%,100%{{transform:none}}}}.d{i}{{animation:d{i} 7.5s ease infinite}}"
        for i in range(3)
    )
    body = text(50, 82, "pay(order)", 44, 700) + text(50, 118, "A mesma chamada para as três.", 24, 500, MIST)
    for i, (label, a, b) in enumerate(keys):
        x = 50 + i * 180
        body += f'<rect x="{x}" y="182" width="164" height="158" rx="20" fill="#0a1813"/>'
        body += f'<g class="d{i}"><rect x="{x}" y="164" width="164" height="158" rx="20" fill="{BEIGE_3}"/>'
        body += f'<rect x="{x + 12}" y="170" width="140" height="126" rx="14" fill="{BEIGE_2}"/>'
        body += f'<g class="o{i}"><rect x="{x}" y="164" width="164" height="158" rx="20" fill="#d97f2e"/><rect x="{x + 12}" y="170" width="140" height="126" rx="14" fill="{ORANGE}"/></g>'
        body += text(x + 82, 243, label, 30, 700, GREEN, "middle") + "</g>"
        body += f'<g class="o{i}">' + text(630, 236, a, 34, 650) + text(630, 278, b, 34, 650, MIST) + "</g>"
    body += piece("teclado", 800, 92, 7.4)
    save("strategy", 1000, 390, "Cartão, Pix e boleto respondem à mesma chamada, cada um do seu jeito", GREEN, ON_GREEN, body, css)


def observer():
    names = [("E-mail", "simulado para o cliente"), ("Painel", "avisos na aba Pedidos"), ("Console", "linha no terminal da API")]
    states = ["Pendente", "Pago", "Enviado", "Entregue"]
    css = cycle(4, 10) + "@keyframes w{0%{stroke-dashoffset:300}8%,100%{stroke-dashoffset:0}}.w{stroke-dasharray:300;animation:w 2.5s ease infinite}"
    css += "@keyframes b{0%,6%{transform:none}10%{transform:translateX(10px)}18%,100%{transform:none}}.b{animation:b 2.5s ease infinite}"
    body = piece("smartphone", 210, 178, 19)
    body += text(210, 338, "Pedido", 24, 500, SLATE, "middle")
    for i, s in enumerate(states):
        body += f'<g class="o{i}">' + text(210, 376, s, 36, 700, anchor="middle") + "</g>"
    for i, (name, detail) in enumerate(names):
        y = 85 + i * 120
        body += f'<path class="w" d="M385 205C480 205 470 {y} 580 {y}" fill="none" stroke="{GREEN}" stroke-width="3"/>'
        body += f'<g class="b"><circle cx="594" cy="{y}" r="11" fill="{GREEN}"/>' + text(624, y + 3, name, 32, 700) + text(624, y + 34, detail, 24, 500, SLATE) + "</g>"
    save("observer", 1000, 410, "Cada mudança de status chega ao e-mail, ao painel e ao console", BEIGE, GREEN, body, css)


def singleton():
    css = "@keyframes f{to{stroke-dashoffset:-44}}.f{stroke-dasharray:4 18;animation:f 1.6s linear infinite}"
    body = ""
    for i, name in enumerate(["Produtos", "Checkout", "Pedidos", "Avisos"]):
        y = 67 + i * 92
        line = f'd="M200 {y}C300 {y} 280 205 370 205" fill="none"'
        body += text(50, y + 10, name, 30, 650)
        body += f'<path {line} stroke="{GREEN_3}" stroke-width="2"/><path class="f" {line} stroke="{ORANGE}" stroke-width="5" stroke-linecap="round"/>'
    body += f'<circle cx="382" cy="205" r="13" fill="{ORANGE}"/>'
    body += text(412, 200, "Uma engine", 36, 700) + text(412, 235, "para todas as sessões", 24, 500, MIST)
    body += piece("monitor", 822, 212, 4.9)
    save("singleton", 1000, 410, "Produtos, checkout, pedidos e avisos usam a mesma engine do banco", GREEN, ON_GREEN, body, css)


def footer():
    body = text(46, 150, "Agora", 112, 700) + text(46, 262, "desmonte.", 112, 700)
    body += text(46, 352, "Licença MIT. Use para estudar, copiar e quebrar.", 23, 500, MIST)
    body += pile(785, 385, 5.7)
    save("rodape", 1000, 430, "Agora desmonte. Licença MIT.", GREEN, ON_GREEN, body)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for make in (hero, buttons, facade, factory, strategy, observer, singleton, footer):
        make()
