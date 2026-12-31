// The package names a declaration file it does not ship: this declares the one call the DICOM reader makes.
declare module "jpeg-lossless-decoder-js" {
  export class Decoder {
    decompress(buffer: ArrayBuffer, offset: number, length: number): ArrayBuffer;
  }
}
