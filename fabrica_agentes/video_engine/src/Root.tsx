import React from "react";
import { Composition } from "remotion";
import { Video } from "./Video";
import { ALTO, ANCHO, FPS } from "./constants";
import escenasJson from "../public/scenes.json";
import subtitulosJson from "../public/subtitles.json";
import { Escenas, Subtitulo } from "./types";

const datos = escenasJson as Escenas;
const subtitulos = subtitulosJson as Subtitulo[];

export const Root: React.FC = () => (
  <Composition
    id="Infografia"
    component={Video}
    durationInFrames={Math.max(1, Math.ceil(datos.duracion_total * FPS))}
    fps={FPS}
    width={ANCHO}
    height={ALTO}
    defaultProps={{ escenas: datos.escenas, subtitulos }}
  />
);
