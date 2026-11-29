/**
 * The identifier the app draws for what it sends more than once if need be, such as a
 * message or a tapped effort: a version 4 UUID, drawn with the browser's random source,
 * which works on any address, secure or not.
 */

/** Bytes of a UUID. */
const UUID_BYTES = 16;

/** Byte holding the version in its high four bits. */
const VERSION_BYTE = 6;

/** Keeps the random low four bits of the version byte. */
const VERSION_KEPT_BITS = 0x0f;

/** The version 4, set in the high four bits of its byte. */
const VERSION_4 = 0x40;

/** Byte holding the variant in its high two bits. */
const VARIANT_BYTE = 8;

/** Keeps the random low six bits of the variant byte. */
const VARIANT_KEPT_BITS = 0x3f;

/** The RFC 4122 variant, set in the high two bits of its byte. */
const VARIANT_RFC_4122 = 0x80;

/** Where the hyphens go, as lengths of the hexadecimal groups. */
const GROUP_LENGTHS = [8, 4, 4, 4, 12] as const;

/**
 * Draw a new identifier for a message or a tap.
 *
 * @returns A version 4 UUID, such as "8f14e45f-ceea-467f-a1f0-7a9e5c1b2d3e".
 */
export function newClientId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(UUID_BYTES));
  bytes[VERSION_BYTE] = ((bytes[VERSION_BYTE] ?? 0) & VERSION_KEPT_BITS) | VERSION_4;
  bytes[VARIANT_BYTE] = ((bytes[VARIANT_BYTE] ?? 0) & VARIANT_KEPT_BITS) | VARIANT_RFC_4122;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  const groups: string[] = [];
  let start = 0;
  for (const length of GROUP_LENGTHS) {
    groups.push(hex.slice(start, start + length));
    start += length;
  }
  return groups.join("-");
}
