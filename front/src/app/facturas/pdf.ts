import { ArchivoPdf, validarArchivo } from './prefactura.domain';

export interface PdfLeido extends ArchivoPdf {
  base64: string;
}

/**
 * Lee un PDF y devuelve su contenido en base64 (para enviarlo al servicio) junto con su nombre,
 * tamaño y huella SHA-256. El archivo no se guarda en ninguna parte.
 */
export async function leerPdf(archivo: File): Promise<PdfLeido> {
  const errores = validarArchivo({ nombre: archivo.name, tamanoBytes: archivo.size });
  if (errores.length) throw new Error(errores[0]);

  const bytes = new Uint8Array(await leerBytes(archivo));
  // Un PDF empieza por "%PDF". Evita enviar archivos con extensión engañosa.
  if (String.fromCharCode(...bytes.slice(0, 4)) !== '%PDF') throw new Error('El archivo no es un PDF válido.');

  const hash = await crypto.subtle.digest('SHA-256', bytes);
  return {
    nombre: archivo.name,
    tamanoBytes: archivo.size,
    sha256: [...new Uint8Array(hash)].map((b) => b.toString(16).padStart(2, '0')).join(''),
    base64: aBase64(bytes),
  };
}

function aBase64(bytes: Uint8Array): string {
  let binario = '';
  const tramo = 0x8000; // por tramos para no desbordar la pila con archivos grandes
  for (let i = 0; i < bytes.length; i += tramo) {
    binario += String.fromCharCode(...bytes.subarray(i, i + tramo));
  }
  return btoa(binario);
}

function leerBytes(archivo: Blob): Promise<ArrayBuffer> {
  if (typeof archivo.arrayBuffer === 'function') return archivo.arrayBuffer();
  return new Promise((resolve, reject) => {
    const lector = new FileReader();
    lector.onload = () => resolve(lector.result as ArrayBuffer);
    lector.onerror = () => reject(lector.error);
    lector.readAsArrayBuffer(archivo);
  });
}
