import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Escena } from "../types";
import { ACENTO, FUENTE, TARJETA, TEXTO } from "../constants";
import { Pastilla } from "./Pastilla";

// Tarjeta central redondeada con puntos clave que aparecen uno a uno.
export const CardListScene: React.FC<{ escena: Escena }> = ({ escena }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tarjeta = spring({ frame, fps, config: { damping: 200 } });
  const puntos = escena.puntos ?? [];

  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: "0 80px" }}>
      <div style={{ position: "absolute", top: 240, width: "100%", display: "flex", justifyContent: "center" }}>
        <Pastilla texto={escena.titulo ?? ""} opacidad={tarjeta} />
      </div>
      <div
        style={{
          width: "100%",
          background: TARJETA,
          borderRadius: 56,
          padding: "60px 60px",
          transform: `translateY(${(1 - tarjeta) * 60}px)`,
          opacity: tarjeta,
          boxShadow: "0 20px 50px rgba(0,0,0,0.35)",
        }}
      >
        {puntos.map((punto, i) => {
          const entrada = spring({ frame: frame - 12 - i * 14, fps, config: { damping: 200 } });
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 32, marginBottom: 40, opacity: entrada, transform: `translateX(${(1 - entrada) * -40}px)` }}>
              <div style={{ minWidth: 72, height: 72, borderRadius: 36, background: ACENTO, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FUENTE, fontWeight: 900, fontSize: 40, color: "#0F172A" }}>
                {i + 1}
              </div>
              <div style={{ color: TEXTO, fontFamily: FUENTE, fontSize: 50, lineHeight: 1.25 }}>{punto}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
