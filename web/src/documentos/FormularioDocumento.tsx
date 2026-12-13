import { useId, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { Boton } from "../componentes/Boton";
import { Tarjeta } from "../componentes/Tarjeta";
import { leerArchivo, MAX_TEXTO, MAX_TITULO, mensajeErrorDocumentos, useSubirDocumento } from "./consultas";

type Props = {
  /** La cuenta demo ve el formulario apagado. */
  esDemo: boolean;
};

const numero = (n: number) => n.toLocaleString("es-CO");

/**
 * Subir un documento: título y texto pegado, o un .txt / .md que se lee en el navegador (el archivo no se sube,
 * solo su texto). La API rechaza el texto si parece traer datos personales y aquí se muestra su mensaje.
 */
export function FormularioDocumento({ esDemo }: Props) {
  const subir = useSubirDocumento();
  const [titulo, setTitulo] = useState("");
  const [texto, setTexto] = useState("");
  const [archivo, setArchivo] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [listo, setListo] = useState<string | null>(null);
  const entrada = useRef<HTMLInputElement>(null);
  const id = useId();

  async function elegirArchivo(evento: ChangeEvent<HTMLInputElement>) {
    const elegido = evento.target.files?.[0];
    evento.target.value = ""; // para poder elegir el mismo archivo otra vez
    if (!elegido) return;
    setAviso(null);
    setListo(null);
    try {
      const leido = await leerArchivo(elegido);
      setTexto(leido.texto);
      setTitulo((actual) => (actual.trim() ? actual : leido.titulo));
      setArchivo(elegido.name);
    } catch (e) {
      setAviso(e instanceof Error ? e.message : "No pudimos leer el archivo.");
    }
  }

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (esDemo || subir.isPending) return;
    setListo(null);
    const nuevo = { titulo: titulo.trim(), texto: texto.trim() };
    const falta = !nuevo.titulo
      ? "Escribe un título para el documento."
      : !nuevo.texto
        ? "Pega el texto del documento o elige un archivo .txt o .md."
        : null;
    setAviso(falta);
    if (falta) return;
    subir.mutate(nuevo, {
      onSuccess: (documento) => {
        setTitulo("");
        setTexto("");
        setArchivo(null);
        setListo(`Subiste «${documento.titulo}». Ahora puedes generar preguntas con la IA.`);
      },
    });
  }

  const error = aviso ?? (subir.isError ? mensajeErrorDocumentos(subir.error, esDemo) : null);

  return (
    <Tarjeta className="documentos-formulario" aria-labelledby={`${id}-titulo-seccion`}>
      <h2 id={`${id}-titulo-seccion`}>Subir un documento</h2>

      <div className="documentos-aviso documentos-aviso-datos" role="note">
        <strong>No subas documentos con datos personales.</strong>
        <span>
          Quita nombres de personas, cédulas, teléfonos, correos y direcciones antes de subirlo. El texto va a la IA
          y no puede llevar datos de nadie.
        </span>
      </div>

      <form className="documentos-campos" onSubmit={enviar} noValidate>
        <fieldset disabled={esDemo || subir.isPending}>
          <legend className="solo-lector">Documento nuevo</legend>

          <label className="documentos-campo" htmlFor={`${id}-titulo`}>
            <span>Título</span>
            <input
              id={`${id}-titulo`}
              className="campo-texto"
              value={titulo}
              maxLength={MAX_TITULO}
              placeholder="Por ejemplo: Protocolo de atención en ventanilla"
              onChange={(e) => setTitulo(e.target.value)}
            />
          </label>

          <label className="documentos-campo" htmlFor={`${id}-texto`}>
            <span>Texto</span>
            <textarea
              id={`${id}-texto`}
              className="campo-texto documentos-texto"
              value={texto}
              maxLength={MAX_TEXTO}
              rows={10}
              placeholder="Pega aquí el texto del protocolo, la circular o el manual."
              aria-describedby={`${id}-cuenta`}
              onChange={(e) => {
                setTexto(e.target.value);
                setArchivo(null);
              }}
            />
          </label>
          <p id={`${id}-cuenta`} className="secundario documentos-cuenta">
            {numero(texto.length)} de {numero(MAX_TEXTO)} caracteres
            {archivo ? ` · leído de ${archivo}` : ""}
          </p>

          <div className="documentos-archivo">
            <Boton variante="secundario" onClick={() => entrada.current?.click()}>
              Elegir un archivo .txt o .md
            </Boton>
            <input
              ref={entrada}
              type="file"
              hidden
              aria-label="Archivo .txt o .md"
              accept=".txt,.md,.markdown,text/plain,text/markdown"
              onChange={(e) => void elegirArchivo(e)}
            />
            <span className="secundario">Se lee en tu navegador: solo se guarda el texto.</span>
          </div>

          <div className="documentos-enviar">
            <Boton type="submit" aria-busy={subir.isPending}>
              {subir.isPending ? "Subiendo…" : "Subir documento"}
            </Boton>
          </div>
        </fieldset>
      </form>

      <div role="status" aria-live="polite" className="documentos-zona-aviso">
        {listo && <p className="documentos-aviso documentos-aviso-ok">{listo}</p>}
      </div>
      {error && (
        <p className="documentos-aviso documentos-aviso-error" role="alert">
          {error}
        </p>
      )}
    </Tarjeta>
  );
}
