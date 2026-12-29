import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import { Escena, Subtitulo } from "./types";
import { FONDO, FPS } from "./constants";
import { HookScene } from "./components/HookScene";
import { ComparisonScene } from "./components/ComparisonScene";
import { CardListScene } from "./components/CardListScene";
import { QuoteScene } from "./components/QuoteScene";
import { Subtitles } from "./components/Subtitles";

const Escena_: React.FC<{ escena: Escena }> = ({ escena }) => {
  switch (escena.tipo) {
    case "hook":
      return <HookScene escena={escena} />;
    case "comparison":
      return <ComparisonScene escena={escena} />;
    case "cardlist":
      return <CardListScene escena={escena} />;
    case "quote":
      return <QuoteScene escena={escena} />;
  }
};

// Orquesta las escenas (con sus tiempos), la voz en off y los subtítulos.
export const Video: React.FC<{ escenas: Escena[]; subtitulos: Subtitulo[] }> = ({ escenas, subtitulos }) => {
  return (
    <AbsoluteFill style={{ background: FONDO }}>
      {escenas.map((escena, i) => {
        const desde = Math.round(escena.inicio * FPS);
        const duracion = Math.max(1, Math.round((escena.fin - escena.inicio) * FPS));
        return (
          <Sequence key={i} from={desde} durationInFrames={duracion}>
            <Escena_ escena={escena} />
          </Sequence>
        );
      })}
      <Audio src={staticFile("audio.mp3")} />
      <Subtitles subtitulos={subtitulos} />
    </AbsoluteFill>
  );
};
