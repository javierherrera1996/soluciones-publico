// Los cuatro juegos de confianza (HAC-28 a HAC-31). Cada uno arma su `decision` con la forma de
// contratos/schemas/confianza_decision.schema.json y la entrega con `alConfirmar`; la página la guarda.
import { useId, useState } from "react";
import { Boton } from "../componentes/Boton";
import { clases } from "../componentes/clases";
import { FilaFichas, Repartidor } from "./piezas";
import { FICHAS, RECIBIDOS, TAMANO_GRUPO, TRIPLE, UMBRAL, fichas, pagoBienes, tablaCompleta } from "./reglas";
import type { DecisionPorJuego, JuegoConfianza } from "./tipos";

type PropsJuego<J extends JuegoConfianza> = {
  alConfirmar: (decision: DecisionPorJuego[J]) => void;
  guardando: boolean;
};

function BotonConfirmar({ guardando, disabled, onClick, children }: {
  guardando: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: string;
}) {
  return (
    <div className="juego-confirmar">
      <Boton onClick={onClick} disabled={guardando || disabled}>
        {guardando ? "Guardando…" : children}
      </Boton>
    </div>
  );
}

// Dictador -------------------------------------------------------------------------------------------

export function JuegoDictador({ alConfirmar, guardando }: PropsJuego<"dictador">) {
  const [da, setDa] = useState(0);
  return (
    <div className="juego">
      <p className="juego-instruccion">
        Tienes 10 fichas. Decide cuántas le das a un colega de otra entidad. Ninguno sabe quién es el otro.
      </p>
      <Repartidor
        valor={da}
        alCambiar={setDa}
        nombre="Reparto de tus 10 fichas"
        etiquetaMia="Te quedas"
        etiquetaOtra="Para tu colega"
        accionMas="Una ficha más para tu colega"
        accionMenos="Una ficha menos para tu colega"
        deshabilitado={guardando}
      />
      <p className="juego-resumen">
        Te quedas con <strong>{FICHAS - da}</strong> y tu colega recibe <strong>{da}</strong>.
      </p>
      <p className="secundario">Tu colega también reparte 10 fichas, y lo que te dé se suma a lo tuyo.</p>
      <BotonConfirmar guardando={guardando} onClick={() => alConfirmar({ da })}>
        Confirmar reparto
      </BotonConfirmar>
    </div>
  );
}

// Ultimátum ------------------------------------------------------------------------------------------

export function JuegoUltimatum({ alConfirmar, guardando }: PropsJuego<"ultimatum">) {
  const [oferta, setOferta] = useState(0);
  const [minimo, setMinimo] = useState<number | null>(null);
  const nombre = useId();
  return (
    <div className="juego">
      <p className="juego-instruccion">
        Haces dos cosas: propones un reparto de 10 fichas y decides qué ofertas aceptarías tú. Si tu colega no acepta
        tu oferta, ninguno de los dos gana en esa parte.
      </p>

      <section className="juego-parte" aria-labelledby={`${nombre}-1`}>
        <h3 id={`${nombre}-1`}>
          <span className="juego-paso">1</span> Tu oferta
        </h3>
        <Repartidor
          valor={oferta}
          alCambiar={setOferta}
          nombre="Tu oferta de 10 fichas"
          etiquetaMia="Te quedas"
          etiquetaOtra="Le ofreces"
          accionMas="Ofrecer una ficha más"
          accionMenos="Ofrecer una ficha menos"
          deshabilitado={guardando}
        />
        <p className="juego-resumen">
          Si tu colega acepta, te quedas con <strong>{FICHAS - oferta}</strong> y recibe <strong>{oferta}</strong>.
          Si no acepta, nadie gana.
        </p>
      </section>

      <section className="juego-parte" aria-labelledby={`${nombre}-2`}>
        <h3 id={`${nombre}-2`}>
          <span className="juego-paso">2</span> Si te ofrecen a ti
        </h3>
        <fieldset className="minimo" disabled={guardando}>
          <legend>¿Desde cuántas fichas aceptas una oferta?</legend>
          <div className="minimo-opciones">
            {Array.from({ length: FICHAS + 1 }, (_, n) => {
              const acepta = minimo !== null && n >= minimo;
              return (
                <label
                  key={n}
                  className={clases("minimo-opcion", minimo !== null && (acepta ? "minimo-acepta" : "minimo-rechaza"))}
                >
                  <input
                    type="radio"
                    name={`${nombre}-minimo`}
                    value={n}
                    checked={minimo === n}
                    onChange={() => setMinimo(n)}
                    aria-label={fichas(n)}
                  />
                  <span className="minimo-numero" aria-hidden="true">
                    {n}
                  </span>
                  <span className="minimo-texto" aria-hidden="true">
                    {minimo === null ? " " : acepta ? "Sí" : "No"}
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>
        <p className="juego-resumen" aria-live="polite">
          {minimo === null
            ? "Toca el número más bajo que aceptarías."
            : minimo === 0
              ? "Aceptas cualquier oferta, incluso 0 fichas."
              : `Aceptas ofertas de ${fichas(minimo)} o más. Si te ofrecen menos, nadie gana en esa parte.`}
        </p>
      </section>

      <BotonConfirmar
        guardando={guardando}
        disabled={minimo === null}
        onClick={() => minimo !== null && alConfirmar({ oferta, minimo_aceptable: minimo })}
      >
        Confirmar
      </BotonConfirmar>
    </div>
  );
}

// Confianza ------------------------------------------------------------------------------------------

function FilaDevolver({ recibido, valor, alCambiar, deshabilitado }: {
  recibido: number;
  valor: number | null;
  alCambiar: (n: number) => void;
  deshabilitado: boolean;
}) {
  const id = useId();
  const fijar = (n: number) => alCambiar(Math.max(0, Math.min(recibido, n)));
  return (
    <div className={clases("fila-devolver", valor === null && "fila-devolver-vacia")}>
      <label htmlFor={id} className="fila-devolver-titulo">
        Si te llegan <strong>{recibido}</strong>
        <span className="secundario"> (te enviaron {recibido / TRIPLE})</span>
      </label>
      <input
        id={id}
        type="range"
        min={0}
        max={recibido}
        step={1}
        value={valor ?? 0}
        disabled={deshabilitado}
        aria-valuetext={valor === null ? "Sin elegir" : `Devuelves ${valor}, te quedas ${recibido - valor}`}
        onChange={(e) => fijar(Number(e.currentTarget.value))}
        // Tocar la barra sin moverla también elige (p. ej. devolver 0).
        onPointerUp={(e) => valor === null && fijar(Number(e.currentTarget.value))}
        onKeyUp={(e) => valor === null && fijar(Number(e.currentTarget.value))}
      />
      <p className="fila-devolver-texto">
        {valor === null ? (
          "Sin elegir"
        ) : (
          <>
            Devuelves <strong>{valor}</strong> · te quedas {recibido - valor}
          </>
        )}
      </p>
    </div>
  );
}

export function JuegoConfianza({ alConfirmar, guardando }: PropsJuego<"confianza">) {
  const [envia, setEnvia] = useState(0);
  const [tabla, setTabla] = useState<Record<string, number | null>>(() =>
    Object.fromEntries(RECIBIDOS.map((r) => [String(r), null])),
  );
  const [ultima, setUltima] = useState<number | null>(null);
  const nombre = useId();
  const faltan = RECIBIDOS.filter((r) => tabla[String(r)] === null).length;
  const llegan = TRIPLE * envia;

  const cambiar = (recibido: number, n: number) => {
    setTabla((t) => ({ ...t, [String(recibido)]: n }));
    setUltima(recibido);
  };
  const completar = () => {
    if (ultima === null) return;
    const proporcion = (tabla[String(ultima)] ?? 0) / ultima;
    setTabla((t) =>
      Object.fromEntries(RECIBIDOS.map((r) => [String(r), t[String(r)] ?? Math.round(r * proporcion)])),
    );
  };
  const listo = tablaCompleta(tabla);

  return (
    <div className="juego">
      <p className="juego-instruccion">
        Lo que envías a tu colega llega <strong>triplicado</strong>. Después tu colega decide cuánto te devuelve. Tú
        también decides cuánto devolverías si te enviaran a ti.
      </p>

      <section className="juego-parte" aria-labelledby={`${nombre}-1`}>
        <h3 id={`${nombre}-1`}>
          <span className="juego-paso">1</span> ¿Cuánto envías?
        </h3>
        <Repartidor
          valor={envia}
          alCambiar={setEnvia}
          nombre="Fichas que envías"
          etiquetaMia="Te quedas"
          etiquetaOtra="Envías"
          accionMas="Enviar una ficha más"
          accionMenos="Enviar una ficha menos"
          tonoOtra="naranja"
          deshabilitado={guardando}
          debajoOtra={
            <div className={clases("triple", envia > 0 && "triple-activo")}>
              <span className="triple-por" aria-hidden="true">
                ×3
              </span>
              <p aria-live="polite">
                A tu colega le llegan{" "}
                <strong key={envia} className="triple-numero">
                  {llegan}
                </strong>
              </p>
              <FilaFichas cuantas={llegan} clase="triple-fichas" />
            </div>
          }
        />
      </section>

      <section className="juego-parte" aria-labelledby={`${nombre}-2`}>
        <h3 id={`${nombre}-2`}>
          <span className="juego-paso">2</span> Si te envían a ti, ¿cuánto devuelves?
        </h3>
        <p className="secundario">
          Decide para cada caso. Lo que te llega ya viene triplicado; lo que no devuelvas es tuyo.
        </p>
        <div className="tabla-devolver">
          {RECIBIDOS.map((r) => (
            <FilaDevolver
              key={r}
              recibido={r}
              valor={tabla[String(r)] ?? null}
              alCambiar={(n) => cambiar(r, n)}
              deshabilitado={guardando}
            />
          ))}
        </div>
        {faltan > 0 && ultima !== null && (
          <Boton variante="secundario" onClick={completar} disabled={guardando}>
            Completar las que faltan en la misma proporción
          </Boton>
        )}
      </section>

      <p className="juego-resumen" aria-live="polite">
        {listo ? "Listo: decidiste los 10 casos." : `Te faltan ${faltan === 1 ? "1 caso" : `${faltan} casos`} por decidir.`}
      </p>
      <BotonConfirmar
        guardando={guardando}
        disabled={!listo}
        onClick={() => listo && alConfirmar({ envia, devuelve: tabla as Record<string, number> })}
      >
        Confirmar
      </BotonConfirmar>
    </div>
  );
}

// Bienes públicos ------------------------------------------------------------------------------------

export function BarraUmbral({ aporta }: { aporta: number }) {
  const faltan = Math.max(0, UMBRAL - aporta);
  return (
    <div className="umbral">
      <p className="umbral-cabeza">
        <span>Meta del grupo</span>
        <strong>
          {aporta} de {UMBRAL}
        </strong>
      </p>
      <div
        className="umbral-barra"
        role="img"
        aria-label={`Tu aporte llena ${aporta} de ${UMBRAL}. Faltan ${faltan} entre los otros ${TAMANO_GRUPO - 1}.`}
      >
        <span className="umbral-tuyo" style={{ width: `${(aporta / UMBRAL) * 100}%` }} />
        <span className="umbral-faltan" style={{ left: `${(aporta / UMBRAL) * 100}%`, right: 0 }} />
        <span className="umbral-meta" aria-hidden="true">
          {UMBRAL}
        </span>
      </div>
      <p className="umbral-leyenda">
        <span className="umbral-muestra umbral-muestra-tuyo" aria-hidden="true" /> Tu aporte: {aporta}
        <span className="umbral-muestra umbral-muestra-faltan" aria-hidden="true" /> Faltan {faltan} entre los otros{" "}
        {TAMANO_GRUPO - 1}
      </p>
    </div>
  );
}

export function JuegoBienes({ alConfirmar, guardando }: PropsJuego<"bienes_publicos">) {
  const [aporta, setAporta] = useState(0);
  const [, ejemplo] = pagoBienes({ aporta }, Array.from({ length: TAMANO_GRUPO - 1 }, () => ({ aporta })));
  return (
    <div className="juego">
      <p className="juego-instruccion">
        Juegas en un grupo de 4. Cada uno decide cuánto de sus 10 fichas pone en un fondo común. Si entre todos juntan{" "}
        <strong>20 o más</strong>, el fondo se duplica y se reparte por igual entre los 4. Si no, el fondo se pierde.
      </p>
      <Repartidor
        valor={aporta}
        alCambiar={setAporta}
        nombre="Fichas que pones en el fondo común"
        etiquetaMia="Te quedas"
        etiquetaOtra="Al fondo común"
        accionMas="Poner una ficha más en el fondo"
        accionMenos="Poner una ficha menos en el fondo"
        tonoOtra="morado"
        deshabilitado={guardando}
      />
      <BarraUmbral aporta={aporta} />
      <p className="juego-resumen" aria-live="polite">
        Por ejemplo, si los otros 3 ponen lo mismo que tú, juntan <strong>{ejemplo.total}</strong>
        {ejemplo.se_logro
          ? `: el fondo se duplica a ${ejemplo.fondo} y a cada uno le tocan ${ejemplo.a_cada_uno}. Terminarías con ${ejemplo.ganaste}.`
          : `, no llegan a ${UMBRAL} y el fondo se pierde. Terminarías con ${ejemplo.ganaste}.`}
      </p>
      <BotonConfirmar guardando={guardando} onClick={() => alConfirmar({ aporta })}>
        Confirmar aporte
      </BotonConfirmar>
    </div>
  );
}
