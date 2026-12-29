import React from "react";
import { Icono as NombreIcono } from "../types";
import { ACENTO } from "../constants";

// Iconos vectoriales simples (SVG inline, sin archivos externos).
export const Icono: React.FC<{ nombre: NombreIcono; tamano?: number; color?: string }> = ({
  nombre,
  tamano = 260,
  color = ACENTO,
}) => {
  const trazo = { fill: "none", stroke: color, strokeWidth: 14, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  let contenido: React.ReactNode;
  switch (nombre) {
    case "persona":
      contenido = (
        <>
          <circle cx="100" cy="60" r="34" fill={color} />
          <path d="M40 180 Q40 110 100 110 Q160 110 160 180 Z" fill={color} />
        </>
      );
      break;
    case "reloj":
      contenido = (
        <>
          <circle cx="100" cy="100" r="78" {...trazo} />
          <path d="M100 52 L100 100 L134 120" {...trazo} />
        </>
      );
      break;
    case "corazon":
      contenido = <path d="M100 170 C20 110 30 40 80 45 C95 47 100 60 100 60 C100 60 105 47 120 45 C170 40 180 110 100 170 Z" fill={color} />;
      break;
    case "bombilla":
      contenido = (
        <>
          <circle cx="100" cy="90" r="60" {...trazo} />
          <rect x="78" y="150" width="44" height="30" rx="6" fill={color} />
          <path d="M88 96 L100 110 L112 96" {...trazo} />
        </>
      );
      break;
    case "flecha":
      contenido = <path d="M30 100 L160 100 M120 60 L170 100 L120 140" {...trazo} />;
      break;
  }
  return (
    <svg width={tamano} height={tamano} viewBox="0 0 200 200">
      {contenido}
    </svg>
  );
};
