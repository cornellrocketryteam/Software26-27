export function validOperatorCode(code: string): boolean {
  return /^[0-9]{6}$/.test(code)
    || (code.length >= 24 && code.length <= 512 && /^[\x20-\x7e]+$/.test(code));
}
