import { buildPile, LAYERS, STACK_ORDER, type Kind } from "../lib/media";

type PileProps = {
  kinds: Kind[];
  /** Tamanho do palco em cm do modelo: define a proporção e o teto de escala. */
  width?: number;
  height?: number;
  maxScale?: number;
  /** Mantém as peças ausentes montadas para entrarem e saírem com transição. */
  live?: boolean;
  className?: string;
};

/** A pilha montada só com as peças escolhidas. Decorativa: a lista ao lado traz os mesmos dados. */
export function Pile({
  kinds,
  width = 74,
  height = 50,
  maxScale = 1.5,
  live = false,
  className = "",
}: PileProps) {
  const pile = buildPile(kinds);
  const scale = Math.min(maxScale, width / (pile.half * 2), height / (pile.bottom - pile.top || 1));
  const cm = (value: number) => `${(value * 100) / width}cqw`;

  return (
    <div className={`pile ${className}`} style={{ aspectRatio: `${width} / ${height}` }} aria-hidden="true">
      {(live ? STACK_ORDER : pile.pieces.map((piece) => piece.kind)).map((kind) => {
        const layer = LAYERS[kind];
        const piece = pile.pieces.find((entry) => entry.kind === kind);
        // Peça ausente espera acima do lugar que ocuparia.
        const y = piece
          ? (piece.y - pile.bottom) * scale
          : ((buildPile([...kinds, kind]).pieces.find((entry) => entry.kind === kind)?.y ?? 0) -
              pile.bottom) *
              scale -
            9;
        return (
          <div
            key={kind}
            className="pile-piece"
            style={{
              width: cm(layer.width),
              height: cm(layer.height),
              transform: `translate3d(-50%, calc(-50% + ${cm(y)}), 0) scale(${scale})`,
              opacity: piece ? 1 : 0,
            }}
          >
            <img src={layer.src} alt="" decoding="async" />
            {layer.contact && (
              <img
                src={layer.contact}
                alt=""
                decoding="async"
                className="pile-contact"
                style={{ opacity: piece?.touching ? 1 : 0 }}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
