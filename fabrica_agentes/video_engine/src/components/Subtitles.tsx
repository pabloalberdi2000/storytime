import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { Subtitulo } from "../types";
import { ACENTO, FUENTE } from "../constants";

// Caja blanca redondeada en la franja inferior; la palabra activa va sobre pastilla amarilla.
export const Subtitles: React.FC<{ subtitulos: Subtitulo[] }> = ({ subtitulos }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const activo = subtitulos.find((s) => t >= s.inicio && t < s.fin);
  if (!activo) return null;

  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 300, display: "flex", justifyContent: "center" }}>
      <div
        style={{
          background: "#FFFFFF",
          borderRadius: 44,
          padding: "26px 40px",
          maxWidth: 940,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: 12,
          boxShadow: "0 12px 36px rgba(0,0,0,0.35)",
        }}
      >
        {activo.palabras.map((palabra, i) => {
          const resaltada = i === activo.activa;
          return (
            <span
              key={i}
              style={{
                fontFamily: FUENTE,
                fontWeight: 900,
                fontSize: 66,
                lineHeight: 1.15,
                textTransform: "uppercase",
                color: resaltada ? "#0F172A" : "#334155",
                background: resaltada ? ACENTO : "transparent",
                borderRadius: 18,
                padding: resaltada ? "0 16px" : "0 4px",
              }}
            >
              {palabra}
            </span>
          );
        })}
      </div>
    </div>
  );
};
