import { clases } from "./clases";

/**
 * Logo de Valentina (dos personas que se abrazan y forman un corazón) y el wordmark «ConfiApp» en texto real.
 * «Confi» va en marino y «App» en azul.
 * El logo no se redibuja; sobre fondos oscuros va en una placa blanca redondeada para que la mitad marina se vea.
 * Con el wordmark, el logo es decorativo (alt vacío) y el lector de pantalla oye «ConfiApp» de corrido; sin él, el
 * logo lleva alt «ConfiApp».
 */
export function Marca({ grande = false, sinTexto = false }: { grande?: boolean; sinTexto?: boolean }) {
  return (
    <span className={clases("marca", grande && "marca-grande")}>
      <span className="marca-placa">
        <img
          className="marca-logo"
          src="/marca/logo-confia-128.png"
          srcSet="/marca/logo-confia-128.png 1x, /marca/logo-confia-256.png 2x"
          alt={sinTexto ? "ConfiApp" : ""}
          width={170}
          height={128}
        />
      </span>
      {!sinTexto && (
        <>
          <span className="marca-lector">ConfiApp</span>
          <span className="marca-texto" aria-hidden="true">
            Confi<span className="marca-ia">App</span>
          </span>
        </>
      )}
    </span>
  );
}
