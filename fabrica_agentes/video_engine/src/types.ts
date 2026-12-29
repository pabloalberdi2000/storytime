// Tipos que coinciden con los JSON que escribe Python (scenes.json y subtitles.json).

export type TipoEscena = "hook" | "comparison" | "cardlist" | "quote";
export type Icono = "persona" | "reloj" | "corazon" | "bombilla" | "flecha";

export interface Barra {
  etiqueta: string;
  valor: number;
}

export interface Escena {
  tipo: TipoEscena;
  inicio: number;          // segundos (calculado por Python a partir del audio de la escena)
  fin: number;
  titulo?: string;
  icono?: Icono;
  cifra?: string;          // comparison: cifra destacada arriba
  barras?: Barra[];        // comparison: 2 barras
  puntos?: string[];       // cardlist: puntos clave
  cita?: string;           // quote
  autor?: string;          // quote (opcional)
}

export interface Escenas {
  titulo: string;
  duracion_total: number;
  escenas: Escena[];
}

export interface Subtitulo {
  palabras: string[];
  activa: number;          // índice de la palabra resaltada
  inicio: number;
  fin: number;
}
