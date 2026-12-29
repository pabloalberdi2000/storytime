import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Escena } from "../types";
import { Pastilla } from "./Pastilla";
import { Icono } from "./Icono";

// Gancho: título en pastilla amarilla arriba, icono/personaje SVG animado en el centro.
export const HookScene: React.FC<{ escena: Escena }> = ({ escena }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const entrada = spring({ frame, fps, config: { damping: 200 } });
  const icono = spring({ frame: frame - 8, fps, config: { damping: 12 } });
  const deriva = interpolate(frame, [0, 150], [0, -18]);

  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: "0 90px" }}>
      <div style={{ position: "absolute", top: 260, width: "100%", display: "flex", justifyContent: "center" }}>
        <Pastilla texto={escena.titulo ?? ""} opacidad={entrada} escala={0.9 + 0.1 * entrada} />
      </div>
      <div style={{ transform: `scale(${icono}) translateY(${deriva}px)` }}>
        <Icono nombre={escena.icono ?? "persona"} tamano={520} />
      </div>
    </AbsoluteFill>
  );
};
