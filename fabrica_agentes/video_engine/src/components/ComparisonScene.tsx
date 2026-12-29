import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Escena } from "../types";
import { ACENTO, FUENTE, TARJETA, TEXTO, TEXTO_SUAVE } from "../constants";

const ALTURA_MAX = 760;

// Cifra destacada arriba y dos barras que crecen con spring().
export const ComparisonScene: React.FC<{ escena: Escena }> = ({ escena }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const barras = (escena.barras ?? []).slice(0, 2);
  const maximo = Math.max(1, ...barras.map((b) => b.valor));
  const cifraEntrada = spring({ frame, fps, config: { damping: 200 } });

  return (
    <AbsoluteFill style={{ padding: "0 90px", alignItems: "center" }}>
      <div style={{ position: "absolute", top: 260, width: "100%", textAlign: "center" }}>
        <div style={{ color: TEXTO_SUAVE, fontFamily: FUENTE, fontSize: 44, textTransform: "uppercase" }}>
          {escena.titulo}
        </div>
        <div
          style={{
            color: ACENTO,
            fontFamily: FUENTE,
            fontWeight: 900,
            fontSize: 210,
            lineHeight: 1,
            opacity: cifraEntrada,
            transform: `scale(${0.85 + 0.15 * cifraEntrada})`,
          }}
        >
          {escena.cifra}
        </div>
      </div>

      <div style={{ position: "absolute", bottom: 420, width: "100%", display: "flex", justifyContent: "center", gap: 120, alignItems: "flex-end" }}>
        {barras.map((barra, i) => {
          const progreso = spring({ frame: frame - 10 - i * 12, fps, config: { damping: 18 } });
          const altura = (barra.valor / maximo) * ALTURA_MAX * progreso;
          const destacada = barra.valor === maximo;
          return (
            <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 280 }}>
              <div style={{ color: TEXTO, fontFamily: FUENTE, fontWeight: 900, fontSize: 58, marginBottom: 14, opacity: progreso }}>
                {Math.round(barra.valor)}
              </div>
              <div
                style={{
                  width: 280,
                  height: altura,
                  background: destacada ? ACENTO : TARJETA,
                  borderRadius: "36px 36px 12px 12px",
                }}
              />
              <div style={{ marginTop: 22, color: TEXTO, fontFamily: FUENTE, fontSize: 40, textAlign: "center", lineHeight: 1.2, opacity: interpolate(progreso, [0, 1], [0, 1]) }}>
                {barra.etiqueta}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
