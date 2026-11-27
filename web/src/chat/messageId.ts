/**
 * The identifier the app draws for each message: a version 4 UUID, drawn with the
 * browser's random source, which works on any address, secure or not.
 */

/** Bytes of a UUID. */
const UUID_BYTES = 16;

/** Byte holding the version, and the version 4 it is set to. */
const VERSION_BYTE = 6;
const VERSION_4 = 0x40;

/** Byte holding the variant, and the RFC 4122 variant it is set to. */
const VARIANT_BYTE = 8;
const VARIANT_RFC_4122 = 0x80;

/** Where the hyphens go, as lengths of the hexadecimal groups. */
const GROUP_LENGTHS = [8, 4, 4, 4, 12] as const;

/**
 * Draw a new message identifier.
 *
 * @returns A version 4 UUID, such as "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e".
 */
export function newMessageId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(UUID_BYTES));
  bytes[VERSION_BYTE] = ((bytes[VERSION_BYTE] ?? 0) & 0x0f) | VERSION_4;
  bytes[VARIANT_BYTE] = ((bytes[VARIANT_BYTE] ?? 0) & 0x3f) | VARIANT_RFC_4122;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  const groups: string[] = [];
  let start = 0;
  for (const length of GROUP_LENGTHS) {
    groups.push(hex.slice(start, start + length));
    start += length;
  }
  return groups.join("-");
}
