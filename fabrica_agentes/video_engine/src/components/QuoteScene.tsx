import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Escena } from "../types";
import { ACENTO, FUENTE, TEXTO, TEXTO_SUAVE } from "../constants";

// Escena minimalista para reflexiones y cierres: cita centrada con fundido suave.
export const QuoteScene: React.FC<{ escena: Escena }> = ({ escena }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const entrada = spring({ frame, fps, config: { damping: 200 } });
  const linea = interpolate(frame, [0, 40], [0, 220], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: "0 110px" }}>
      <div style={{ width: linea, height: 10, background: ACENTO, borderRadius: 5, marginBottom: 60 }} />
      <div style={{ color: TEXTO, fontFamily: FUENTE, fontWeight: 900, fontSize: 84, lineHeight: 1.22, textAlign: "center", opacity: entrada, transform: `translateY(${(1 - entrada) * 30}px)` }}>
        {escena.cita ?? escena.titulo}
      </div>
      {escena.autor ? (
        <div style={{ marginTop: 50, color: TEXTO_SUAVE, fontFamily: FUENTE, fontSize: 40, opacity: entrada }}>
          {escena.autor}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
