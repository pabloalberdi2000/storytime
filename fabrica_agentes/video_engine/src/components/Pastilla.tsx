import React from "react";
import { ACENTO, FUENTE } from "../constants";

// Pastilla amarilla con el título de la escena.
export const Pastilla: React.FC<{ texto: string; opacidad?: number; escala?: number }> = ({
  texto,
  opacidad = 1,
  escala = 1,
}) => (
  <div
    style={{
      display: "inline-block",
      background: ACENTO,
      color: "#0F172A",
      fontFamily: FUENTE,
      fontWeight: 900,
      fontSize: 62,
      lineHeight: 1.15,
      textTransform: "uppercase",
      borderRadius: 999,
      padding: "22px 52px",
      textAlign: "center",
      maxWidth: 900,
      opacity: opacidad,
      transform: `scale(${escala})`,
    }}
  >
    {texto}
  </div>
);
