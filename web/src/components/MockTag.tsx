/**
 * The tag that marks a part of a screen the API does not serve yet: what it shows is
 * invented by the app and nothing it does is saved.
 */
import { Badge } from "@/components/ui/badge";

/**
 * Mark a part of a screen as a mock.
 *
 * @param props - What is missing.
 * @param props.missing - The API route or behaviour still to build, said on hover.
 * @returns The tag.
 */
export function MockTag({ missing }: { readonly missing: string }) {
  return (
    <Badge
      title={`Mock: ${missing}`}
      className="border border-dashed border-maximal-solid bg-card text-maximal-ink"
    >
      mock
    </Badge>
  );
}
